# Localune for Android · developer preview

The phone connects to your existing Localune PC. Android handles QR scanning, address validation, reconnecting and the connection menu. The signed-in workspace runs in Android System WebView using the UI served by that PC. Models stay on the PC. No Localune cloud service or store account is required.

On HTTPS, the station requests a screen wake lock during avatar calls, Live sessions and video playback. The request ends when the session stops, playback pauses or the workspace is hidden. Returning to an ongoing session requests it again. Keep Android System WebView current. Power saving policies can deny this request. No system timeout is changed.

## Connect

1. Install the preview APK on Android 10 or later. Keep Android System WebView updated.
2. On the PC, open **Settings → Private access** as the station administrator. On older operator installations use **Settings → Access**. The address must be reachable from the phone. The preview does not open ports, modify a firewall or enable network access when you display a code.
3. For home use, join the same private network and use a [configured private listener](../docs/private-network-access.md). Prefer HTTPS. A private IP with plain HTTP sends your password, session and chats unencrypted. Never forward the port to the internet.
4. For travel, enable the existing [Tailscale setup](../docs/plans/private-tailnet-access.md) on the PC. Install Tailscale on Android, join the same tailnet and connect the VPN. Choose the active HTTPS address in Localune. Keep the workstation running. No public Funnel is needed.
5. Scan the **Connect a phone** QR inside the app, select its image, or type the exact private origin. Check it against the PC. Versions through 0.12.1 lack this QR panel, so enter the address manually there. Sign in with your normal station account and complete any MFA challenge. Use **Keep me logged in** only on a trusted device. Android remembers the origin. Plain HTTP always asks before reconnecting.
6. Tap the connection bar to reload or forget this computer. Sign out before forgetting to revoke the session on the PC. Forgetting removes the local address, cookies and web data, and does not delete projects.

The code is a versioned connection hint, `localune:1:<origin>`. It contains no credentials, session tokens or QR service URL. The client accepts canonical private IPv4 addresses with HTTP or HTTPS, and HTTPS device names under `.ts.net`. It checks readiness without redirects. A health response does not prove identity. The WebView restricts navigation to the selected origin. It has no JavaScript bridge to native methods. Web file uploads, external links, notifications and background activity are outside the supported mobile features.

### Dictation and live capture

Use an HTTPS connection trusted by Android, such as your Tailscale address. Plain HTTP on a private IP works for text only. Start dictation or a live capture from the workspace. Check the station name and the requested devices, then allow the request and approve any Android prompts. Camera permission for QR scanning does not give the station permission to capture video. If you denied access permanently, open Android Settings → Apps → Localune → Permissions. Speech recognition and live models run on the station and require their own setup.

## Build a test APK

Use Linux with JDK 21, Android SDK Platform 36 and Build Tools 36.0.0, Bash, curl, zip and sha256sum. The script downloads the checksum-pinned ZXing Core 3.5.4 from Maven Central, compiles Java, runs address and QR tests and verifies the APK signature. It persists a local preview key in the user's state directory so another build can update the preview. Keep that key private. Production distribution requires a separate protected signing key and release process.

```bash
export ANDROID_HOME="$HOME/Android/Sdk"
./android/build.sh
adb install -r android/build/Localune-Android-preview.apk
```

For a private HTTPS server with its own local CA, use the public root certificate obtained on the PC through a trusted channel. Python 3 and OpenSSL are required. The optional build scopes the CA to one private IP, keeps Android certificate and hostname validation and does not install a system trust root.

```bash
LOCALUNE_LAN_IP=192.168.1.20 LOCALUNE_LAN_CA=/path/to/public-root.crt ./android/build.sh
adb install -r android/build/Localune-Android-private.apk
```

The example values must match your PC. Do not publish this private APK, which includes the IP and public CA. Rebuild if either changes. Both variants use the same package name. To replace a preview built with a different key, uninstall it first.

## Verification

Run the APK on an emulator or device. Exercise permission denial, malformed QR rejection, manual entry, both QR sources, login, chat navigation, reconnect and forget. A loopback-only test server on the emulator host can advertise the emulator's gateway as its private address. Use disposable accounts. Test HTTPS failure with an untrusted CA and success with the correct scoped build. Separately test a phone on mobile data with Tailscale connected, then disconnected. Local emulator coverage alone cannot demonstrate travel access.

## Distribution beta 0.3.0

The website APK and Google Play candidate use `dev.localune.mobile`. The personal
preview uses `dev.localune.companion`, so both can be installed together. The beta
uses Android system trust. An IP-specific preview with a local CA does not make
that CA trusted by the distribution app. Use a configured Tailscale HTTPS name
for encrypted access with system trust. Never accept a certificate warning.

Run `LOCALUNE_SIGNING_DIR=/absolute/private/dir ./android/distribution.sh` with
the Android build prerequisites above and the release custodian's directory
(mode 0700, outside the checkout). It must contain separate PKCS12 keystores
`site.p12` and `upload.p12` with aliases site and upload, and one-line password
files `site.pass` and `upload.pass` (all mode 0600). Keep encrypted offline backups.
Never substitute a preview key or check secrets into source. The build downloads
and verifies bundletool 1.18.3, verifies the APK, signs and validates the AAB,
and writes checksums to android/build. The AAB goes to Play Console only.
Configure Play App Signing with the same app signing identity as the website
if switching channels should preserve installations. An upload signature is
distinct from an app signature. Increment versionCode before every Play upload.

For the site copy only the verified generic APK to a new versioned filename in
website/assets/android, update the install template and SHA-256, and test both
languages. Run the website tests and verify the checksum after downloading.
The signed binary is a release input. Builds are not byte-reproducible signatures.
