# Kirana OS: Firebase and Firestore setup

You only do this once. At the end you will have a Firebase project, a login system, and a database. The code is already wired up. Your job is to fill in the keys.

## What is Firestore?

Firestore is Google's online database. It stores data in two levels:

- A **collection** is a group of records, like a folder. Kirana OS uses `products`, `sales`, and `udhaar`.
- A **document** is one record inside a collection, like one file. A product document's ID is its barcode.

You never create collections by hand. The backend creates them the first time it saves something. You can look at the data any time in the Firebase console under **Firestore Database > Data**.

## Steps

**1. Create a Firebase project**
Go to https://console.firebase.google.com, click **Create a project**, and name it `kirana-os`. Turn off Google Analytics if it asks. Click **Create**.

**2. Turn on email login**
In the left menu, go to **Build > Authentication > Get started**. Open the **Email/Password** provider, switch it on, and click **Save**.

**3. Create the Firestore database**
Go to **Build > Firestore Database > Create database**. Choose **Start in production mode**. For location, pick **asia-south1 (Mumbai)** to keep data in India and make it faster. Click **Create**.
The backend uses an admin key, so you do not need to change the security rules.

**4. Download the backend key**
Click the gear icon next to **Project Overview > Project settings > Service accounts**. Click **Generate new private key** and confirm. A JSON file downloads. Rename it to `serviceAccountKey.json` and move it into the `backend` folder.
Keep this file secret. Do not share it or upload it to GitHub.

**5. Set the backend settings**
Run `build.bat` once. It creates `backend\.env` and stops. Open that file and check the three settings. The default values are correct if your key is named `serviceAccountKey.json`.

**6. Connect the Flutter app to Firebase**
Install the Firebase tool once. Open Command Prompt and run:

```
dart pub global activate flutterfire_cli
```

Then open Command Prompt in the Kirana OS folder and run:

```
flutterfire configure
```

Choose your `kirana-os` project, tick **android** and **ios**, and press Enter. This creates `lib\firebase_options.dart` for you. Do not edit that file.

**7. Allow camera access for barcode scanning**
Open `android\app\src\main\AndroidManifest.xml` and add this line just above the `<application` line:

```xml
<uses-permission android:name="android.permission.CAMERA" />
```

For iOS, open `ios\Runner\Info.plist` and add these lines inside the outer `<dict>`:

```xml
<key>NSCameraUsageDescription</key>
<string>Scan product barcodes to record sales</string>
```

**8. Start everything**
1. Double-click `build.bat`. It sets up everything, starts the backend in its own window, and runs the app on your emulator or phone. The first run takes a while because it downloads the AI model.
2. In the app, tap **Create a new account**, enter an email and a password, and sign in.

**9. Add some products**
With the backend running, open a second Command Prompt in the `backend` folder and run:

```
.venv\Scripts\python.exe scripts\seed_products.py
```

This adds sample products. Replace the barcodes in `backend\scripts\seed_products.py` with your real ones, or add products from the API page at http://localhost:8000/docs.

## Quick troubleshooting

| What you see | What to do |
|---|---|
| "Firebase key not found" | `serviceAccountKey.json` is not in the `backend` folder. Redo step 4. |
| "Session expired, please sign in again" | Sign out and sign back in. |
| "Could not reach the server" on a phone | Set `API_BASE_URL` in `assets\.env` to your PC's IP address (see the comments in that file). Phone and PC must be on the same Wi-Fi. |
| "Only 0 left in stock" | Add stock to that product first, from the API page or the seed script. |
