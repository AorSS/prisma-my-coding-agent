# Prisma Mobile (Flutter — Android & iOS)

Native mobile client built for **Prisma Core API (`/api/v1/*`)**.

## Features
- **Core API Auth**: Connects via `Authorization: Bearer <key>` & `?api_key=` for SSE streams.
- **Unified Real-Time SSE (`/api/v1/events/stream`)**: Live updates for chat runs, execution state, parallel Voice Jobs, and approval requests.
- **Shared Rooms & Profiles**: Switch AI profiles (`@prisma`, etc.), switch or create conversation rooms, and see both typed and `🎙️` voice turns in the same room.
- **Inline Approval Cards**: Approve, Always-Allow, or Deny shell/external tool commands from your phone.
- **Voice Commander (Gemini Live WebSocket)**: Connects directly to `ws_url` from `POST /api/v1/profiles/{id}/voice-session`, runs tools via `POST /api/v1/voice/tool-exec`, monitors parallel Voice Jobs, and saves turns via `POST /api/v1/sessions/{id}/voice-turn`.

## Build Android APK (from Prisma host machine)
```bash
cd mobile_flutter
flutter create . --project-name prisma_mobile --platforms=android,ios
flutter pub get
flutter build apk --release
```
Output APK: `build/app/outputs/flutter-apk/app-release.apk`
