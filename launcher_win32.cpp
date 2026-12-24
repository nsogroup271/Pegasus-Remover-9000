#include <windows.h>
#include <string>
#include <shellapi.h>

#pragma comment(lib, "shell32.lib")
#pragma comment(lib, "user32.lib")

#define ID_BTN_LAUNCH 1
#define ID_BTN_BACKEND 2
#define ID_BTN_WAKE 3
#define ID_BTN_EXIT 4

const char* FIXDIR = "C:\\Users\\Diego\\Documents\\bigfootfix";

LRESULT CALLBACK WndProc(HWND hwnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    switch (msg) {
    case WM_CREATE: {
        CreateWindow("STATIC", "Pegasus Launcher", WS_VISIBLE | WS_CHILD | SS_CENTER,
            10, 10, 380, 30, hwnd, NULL, NULL, NULL);
        CreateWindow("BUTTON", "Launch Game", WS_VISIBLE | WS_CHILD | BS_PUSHBUTTON,
            50, 50, 300, 40, hwnd, (HMENU)ID_BTN_LAUNCH, NULL, NULL);
        CreateWindow("BUTTON", "Start Backend (local)", WS_VISIBLE | WS_CHILD | BS_PUSHBUTTON,
            50, 100, 300, 40, hwnd, (HMENU)ID_BTN_BACKEND, NULL, NULL);
        CreateWindow("BUTTON", "Wake Render Backend", WS_VISIBLE | WS_CHILD | BS_PUSHBUTTON,
            50, 150, 300, 40, hwnd, (HMENU)ID_BTN_WAKE, NULL, NULL);
        CreateWindow("BUTTON", "Exit", WS_VISIBLE | WS_CHILD | BS_PUSHBUTTON,
            50, 200, 300, 40, hwnd, (HMENU)ID_BTN_EXIT, NULL, NULL);
        break;
    }
    case WM_COMMAND: {
        switch (LOWORD(wParam)) {
        case ID_BTN_LAUNCH:
            ShellExecuteA(NULL, "open", "cmd.exe", "/c launch.cmd", FIXDIR, SW_SHOW);
            break;
        case ID_BTN_BACKEND:
            ShellExecuteA(NULL, "open", "cmd.exe", "/c start py -3 backend\\server.py --host 0.0.0.0", FIXDIR, SW_SHOW);
            break;
        case ID_BTN_WAKE:
            ShellExecuteA(NULL, "open", "https://pegasus-remover-9000.onrender.com/health/live", NULL, NULL, SW_SHOW);
            break;
        case ID_BTN_EXIT:
            PostQuitMessage(0);
            break;
        }
        break;
    }
    case WM_DESTROY:
        PostQuitMessage(0);
        break;
    }
    return DefWindowProc(hwnd, msg, wParam, lParam);
}

int WINAPI WinMain(HINSTANCE hInst, HINSTANCE hPrev, LPSTR lpCmd, int nShow) {
    WNDCLASS wc = {};
    wc.lpfnWndProc = WndProc;
    wc.hInstance = hInst;
    wc.lpszClassName = "PegasusLauncher";
    wc.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1);
    RegisterClass(&wc);

    HWND hwnd = CreateWindow("PegasusLauncher", "Pegasus Launcher", WS_OVERLAPPEDWINDOW,
        CW_USEDEFAULT, CW_USEDEFAULT, 420, 300, NULL, NULL, hInst, NULL);
    ShowWindow(hwnd, nShow);
    UpdateWindow(hwnd);

    MSG msg;
    while (GetMessage(&msg, NULL, 0, 0)) {
        TranslateMessage(&msg);
        DispatchMessage(&msg);
    }
    return 0;
}