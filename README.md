# Pegasus Remover 9000

C++ ImGui-based launcher for BIGFOOT that connects to a self-hosted backend.

## Structure

- `pegasus_launcher_v2/src/` — C++ ImGui launcher source (BlueLoader base)
- `backend/` — Python backend server (`server.py`)
- `pegasus_launcher_v2/CMakeLists.txt` — CMake build configuration
- `pegasus_launcher_v2/docs/` — Architecture, changelog, QA notes

## Features

- Backend status indicator (green/red dot)
- Launch game button
- Settings (backend URL + username, saved to `bigfoot_backend.ini`)
- Tabs: Main / Settings / Logs
- Pink accent theme, "Pegasus Remover" header
- Stable build only

## Build

Requires Visual Studio 2022 + CMake. Open `pegasus_launcher_v2/CMakeLists.txt` and build in Release mode.
