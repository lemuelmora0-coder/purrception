#pragma once
/*
 * PUBLIC project config , NOT secrets. The device does not log in to Firebase at all:
 * it writes to /users/{owner}/devices/{token}/... over HTTPS, and the database rule
 * allows it because the token (provisioned over USB into NVS) is registered to that owner.
 *
 * WiFi, owner, token, and weather location are all provisioned over USB serial. There is
 * no API key here.
 */
#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>

#define DB_URL   "https://purrception-app-default-rtdb.asia-southeast1.firebasedatabase.app"

/* Authenticated clip ingest. Audio/IMU clips are POSTed to the local_backend.py server on your PC
 * (100% free, no Firebase Blaze plan needed). Update IP if your PC's Wi-Fi IP changes. */
#define UPLOAD_CLIP_URL "http://192.168.1.29:8080/upload_clip"

#define DEFAULT_LAT 50.8     /* fallback if the browser didn't pass a location */
#define DEFAULT_LON -0.1

/* Provisioned identity (defined in config.c). */
extern char   g_ssid[64], g_pass[64], g_owner[64], g_token[96], g_name[64];
extern char   g_device_id[16];     /* MAC hex , just for the picker handshake */
extern char   g_backend[128];      /* dynamic local_backend.py base URL (auto-synced via RTDB) */
extern double g_lat, g_lon;

/* shared helpers */
void    setstr(char *dst, size_t cap, const char *src);
int64_t now_ms(void);

/* Per-station "last model version pushed to the collar" (OTA gate). Stored in the same "meow" NVS
 * namespace; defaults to 0 when never written. ota.c compares this against RTDB models/<owner>/ver. */
uint32_t nvs_get_model_ver(void);
void     nvs_set_model_ver(uint32_t ver);

/* NVS persistence + USB-serial / BLE wireless provisioning */
bool nvs_load(void);
bool nvs_update_wifi(const char *ssid, const char *pass, const char *name);
int  serial_read_line(char *buf, int cap, int timeout_ms);
bool try_provision(const char *line);
void provision_mode(void);
