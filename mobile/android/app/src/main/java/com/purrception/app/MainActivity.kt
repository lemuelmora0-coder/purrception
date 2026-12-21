package com.purrception.app

import android.Manifest
import android.annotation.SuppressLint
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothProfile
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanResult
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.View
import android.webkit.CookieManager
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.TextView
import android.widget.Toast
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout
import com.google.android.material.bottomnavigation.BottomNavigationView
import com.google.android.material.button.MaterialButton
import com.google.android.material.textfield.TextInputEditText
import org.json.JSONObject
import java.util.UUID

class MainActivity : AppCompatActivity() {

    companion object {
        private const val DASHBOARD_URL = "https://nsqpurrception.streamlit.app/"
        private const val STATION_BLE_NAME = "Purrception-Station"
        private val PROV_SERVICE_UUID = UUID.fromString("4d656f77-0b01-4175-6469-6f0000000001")
        private val PROV_CHAR_UUID = UUID.fromString("4d656f77-0b02-4175-6469-6f0000000001")
    }

    private lateinit var webView: WebView
    private lateinit var swipeRefresh: SwipeRefreshLayout
    private lateinit var splashOverlay: View
    private lateinit var tabDashboard: View
    private lateinit var tabBle: View
    private lateinit var tabAbout: View
    private lateinit var bleStatusText: TextView
    private lateinit var btnScanBle: MaterialButton
    private lateinit var btnSendWifi: MaterialButton
    private lateinit var inputSsid: TextInputEditText
    private lateinit var inputPass: TextInputEditText
    private lateinit var inputStationName: TextInputEditText

    private val handler = Handler(Looper.getMainLooper())
    private var foundStation: BluetoothDevice? = null
    private var activeGatt: BluetoothGatt? = null
    private var isScanning = false

    private val blePermissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { results ->
        if (results.values.all { it }) {
            startBleScan()
        } else {
            bleStatusText.text = "Bluetooth permission is required to find Purrception-Station wirelessly."
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        webView = findViewById(R.id.webView)
        swipeRefresh = findViewById(R.id.swipeRefresh)
        splashOverlay = findViewById(R.id.splashOverlay)
        tabDashboard = findViewById(R.id.tabDashboard)
        tabBle = findViewById(R.id.tabBle)
        tabAbout = findViewById(R.id.tabAbout)
        bleStatusText = findViewById(R.id.bleStatusText)
        btnScanBle = findViewById(R.id.btnScanBle)
        btnSendWifi = findViewById(R.id.btnSendWifi)
        inputSsid = findViewById(R.id.inputSsid)
        inputPass = findViewById(R.id.inputPass)
        inputStationName = findViewById(R.id.inputStationName)

        setupWebView()
        setupBottomNav()
        setupBleButtons()

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (tabDashboard.visibility == View.VISIBLE && webView.canGoBack()) {
                    webView.goBack()
                } else {
                    finish()
                }
            }
        })
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun setupWebView() {
        val cookies = CookieManager.getInstance()
        cookies.setAcceptCookie(true)
        cookies.setAcceptThirdPartyCookies(webView, true)

        webView.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            databaseEnabled = true
            cacheMode = WebSettings.LOAD_DEFAULT
            mixedContentMode = WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE
            userAgentString = userAgentString.replace("; wv", "")
        }

        webView.webChromeClient = WebChromeClient()
        webView.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                return false
            }

            override fun onPageFinished(view: WebView?, url: String?) {
                swipeRefresh.isRefreshing = false
                if (splashOverlay.visibility == View.VISIBLE) {
                    splashOverlay.animate().alpha(0f).setDuration(250).withEndAction {
                        splashOverlay.visibility = View.GONE
                    }.start()
                }
            }
        }

        swipeRefresh.setColorSchemeResources(R.color.pr_navy, R.color.pr_marigold)
        swipeRefresh.setOnRefreshListener { webView.reload() }
        webView.loadUrl(DASHBOARD_URL)
    }

    private fun setupBottomNav() {
        val bottomNav = findViewById<BottomNavigationView>(R.id.bottomNav)
        bottomNav.setOnItemSelectedListener { item ->
            tabDashboard.visibility = if (item.itemId == R.id.nav_dashboard) View.VISIBLE else View.GONE
            tabBle.visibility = if (item.itemId == R.id.nav_ble) View.VISIBLE else View.GONE
            tabAbout.visibility = if (item.itemId == R.id.nav_about) View.VISIBLE else View.GONE
            true
        }
    }

    private fun setupBleButtons() {
        btnScanBle.setOnClickListener { ensureBlePermissionsAndScan() }
        btnSendWifi.setOnClickListener { sendWifiCredentialsOverBle() }
    }

    private fun ensureBlePermissionsAndScan() {
        val needed = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            arrayOf(Manifest.permission.BLUETOOTH_SCAN, Manifest.permission.BLUETOOTH_CONNECT)
        } else {
            arrayOf(Manifest.permission.ACCESS_FINE_LOCATION)
        }
        val missing = needed.filter {
            ContextCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED
        }
        if (missing.isNotEmpty()) {
            blePermissionLauncher.launch(missing.toTypedArray())
        } else {
            startBleScan()
        }
    }

    @SuppressLint("MissingPermission")
    private fun startBleScan() {
        val manager = getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager
        val adapter: BluetoothAdapter? = manager.adapter
        if (adapter == null || !adapter.isEnabled) {
            bleStatusText.text = "Please turn ON Bluetooth on your phone first."
            return
        }
        val scanner = adapter.bluetoothLeScanner ?: return
        if (isScanning) return

        foundStation = null
        btnSendWifi.isEnabled = false
        isScanning = true
        btnScanBle.isEnabled = false
        bleStatusText.text = "Scanning for $STATION_BLE_NAME..."

        val callback = object : ScanCallback() {
            override fun onScanResult(callbackType: Int, result: ScanResult) {
                val dev = result.device
                val name = dev.name ?: result.scanRecord?.deviceName ?: ""
                if (name.equals(STATION_BLE_NAME, ignoreCase = true)) {
                    scanner.stopScan(this)
                    isScanning = false
                    foundStation = dev
                    runOnUiThread {
                        btnScanBle.isEnabled = true
                        btnSendWifi.isEnabled = true
                        bleStatusText.text = "Found $name (${dev.address}) · RSSI ${result.rssi} dBm\nEnter Wi-Fi credentials below and tap Send."
                    }
                }
            }
        }

        scanner.startScan(callback)
        handler.postDelayed({
            if (isScanning) {
                scanner.stopScan(callback)
                isScanning = false
                btnScanBle.isEnabled = true
                if (foundStation == null) {
                    bleStatusText.text = "No Purrception-Station found nearby. Make sure the ESP32-S3 is powered on and flashed with BLE provisioning."
                }
            }
        }, 10000)
    }

    @SuppressLint("MissingPermission")
    private fun sendWifiCredentialsOverBle() {
        val device = foundStation
        if (device == null) {
            Toast.makeText(this, "Scan and find a station first.", Toast.LENGTH_SHORT).show()
            return
        }
        val ssid = inputSsid.text?.toString()?.trim().orEmpty()
        val pass = inputPass.text?.toString().orEmpty()
        val name = inputStationName.text?.toString()?.trim().orEmpty()
        if (ssid.isEmpty()) {
            Toast.makeText(this, "Enter a 2.4 GHz Wi-Fi SSID.", Toast.LENGTH_SHORT).show()
            return
        }

        val json = JSONObject().apply {
            put("ssid", ssid)
            put("pass", pass)
            if (name.isNotEmpty()) put("name", name)
        }.toString()

        btnSendWifi.isEnabled = false
        bleStatusText.text = "Connecting to ${device.address}..."

        activeGatt?.close()
        activeGatt = device.connectGatt(this, false, object : BluetoothGattCallback() {
            override fun onConnectionStateChange(gatt: BluetoothGatt, status: Int, newState: Int) {
                if (newState == BluetoothProfile.STATE_CONNECTED) {
                    runOnUiThread { bleStatusText.text = "Connected! Negotiating BLE packet size..." }
                    if (!gatt.requestMtu(256)) {
                        gatt.discoverServices()
                    }
                } else if (newState == BluetoothProfile.STATE_DISCONNECTED) {
                    gatt.close()
                }
            }

            override fun onMtuChanged(gatt: BluetoothGatt, mtu: Int, status: Int) {
                runOnUiThread { bleStatusText.text = "Discovering provisioning service (MTU $mtu)..." }
                gatt.discoverServices()
            }

            override fun onServicesDiscovered(gatt: BluetoothGatt, status: Int) {
                val svc = gatt.getService(PROV_SERVICE_UUID)
                val chr = svc?.getCharacteristic(PROV_CHAR_UUID)
                if (chr == null) {
                    runOnUiThread {
                        btnSendWifi.isEnabled = true
                        bleStatusText.text = "Provisioning service not found on device. Flash the latest station firmware."
                    }
                    gatt.disconnect()
                    return
                }
                val bytes = json.toByteArray(Charsets.UTF_8)
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                    gatt.writeCharacteristic(chr, bytes, BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT)
                } else {
                    @Suppress("DEPRECATION")
                    chr.value = bytes
                    @Suppress("DEPRECATION")
                    gatt.writeCharacteristic(chr)
                }
            }

            override fun onCharacteristicWrite(
                gatt: BluetoothGatt,
                characteristic: BluetoothGattCharacteristic,
                status: Int
            ) {
                runOnUiThread {
                    btnSendWifi.isEnabled = true
                    if (status == BluetoothGatt.GATT_SUCCESS) {
                        bleStatusText.text = "Wi-Fi credentials sent wirelessly! Your station is rebooting onto '$ssid'."
                        Toast.makeText(this@MainActivity, "Station updated wirelessly! Opening Monitor...", Toast.LENGTH_LONG).show()
                        handler.postDelayed({
                            findViewById<BottomNavigationView>(R.id.bottomNav).selectedItemId = R.id.nav_dashboard
                            webView.reload()
                        }, 2000)
                    } else {
                        bleStatusText.text = "BLE write failed (code $status). Move closer and try again."
                    }
                }
                gatt.disconnect()
            }
        })
    }

    override fun onDestroy() {
        activeGatt?.close()
        super.onDestroy()
    }
}
