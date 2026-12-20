// Firebase web config for the Meowtion project.
//
// The apiKey and these values are NOT secret. They identify the project to the
// browser. Security is enforced by Firebase Auth + the database rules, not by
// hiding this. (Never put a service-account / admin key here.)
//
window.firebaseConfig = {
  apiKey: "AIzaSyC4koL60pFc0ngAGvaD6SKVPaPSWxozh9k",
  authDomain: "purrception-app.firebaseapp.com",
  databaseURL: "https://purrception-app-default-rtdb.asia-southeast1.firebasedatabase.app",
  projectId: "purrception-app",
  storageBucket: "purrception-app.firebasestorage.app",
  messagingSenderId: "124609495445",
  appId: "1:124609495445:web:6bfe65f138a6a7de71b69c",
};

// Bump this when the privacy policy changes; signup records the version a user agreed to.
window.PRIVACY_VERSION = "2026-06-21";
