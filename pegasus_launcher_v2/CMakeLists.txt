
# ================================================================================
# Bot: @imguisource_bot | TG: @ImGui_Source_FIXNEY & @il2cpp_src
# ================================================================================

cmake_minimum_required(VERSION 3.21)
project(BlueLoader VERSION 3.24.0 LANGUAGES CXX)

option(BLUELOADER_BUILD_APP "Build the Windows desktop application" ${WIN32})
include(CTest)

function(blue_warnings target)
  if(MSVC)
    target_compile_options(${target} PRIVATE /W4 /utf-8 /permissive-)
  else()
    target_compile_options(${target} PRIVATE -Wall -Wextra -Wpedantic)
  endif()
endfunction()

add_library(blueloader_core STATIC src/core/localization.cpp src/core/state.cpp)
target_include_directories(blueloader_core PUBLIC src)
target_compile_features(blueloader_core PUBLIC cxx_std_17)
set_target_properties(blueloader_core PROPERTIES CXX_EXTENSIONS OFF)
blue_warnings(blueloader_core)

if(BLUELOADER_BUILD_APP)
  if(NOT WIN32 OR NOT MSVC)
    message(FATAL_ERROR "The desktop application requires Windows and MSVC (Visual Studio 2022). Use -DBLUELOADER_BUILD_APP=OFF for portable tests.")
  endif()
  include(FetchContent)
  FetchContent_Declare(imgui
    GIT_REPOSITORY https://github.com/ocornut/imgui.git
    GIT_TAG v1.91.9b
    GIT_SHALLOW TRUE)
  FetchContent_MakeAvailable(imgui)

  add_library(blueloader_imgui STATIC
    ${imgui_SOURCE_DIR}/imgui.cpp
    ${imgui_SOURCE_DIR}/imgui_draw.cpp
    ${imgui_SOURCE_DIR}/imgui_tables.cpp
    ${imgui_SOURCE_DIR}/imgui_widgets.cpp
    ${imgui_SOURCE_DIR}/backends/imgui_impl_win32.cpp
    ${imgui_SOURCE_DIR}/backends/imgui_impl_dx11.cpp)
  target_include_directories(blueloader_imgui SYSTEM PUBLIC ${imgui_SOURCE_DIR} ${imgui_SOURCE_DIR}/backends)
  target_compile_features(blueloader_imgui PUBLIC cxx_std_17)
  target_compile_definitions(blueloader_imgui PRIVATE UNICODE _UNICODE NOMINMAX WIN32_LEAN_AND_MEAN)
  target_link_libraries(blueloader_imgui PUBLIC d3d11 dxgi d3dcompiler dwmapi)

  add_executable(BlueLoader WIN32
    src/main.cpp
    src/platform/renderer.cpp
    src/platform/window.cpp
    src/ui/fonts.cpp
    src/ui/theme.cpp
    src/ui/view.cpp
    src/ui/chrome.cpp
    src/ui/drawing.cpp
    src/ui/products.cpp
    src/ui/controls.cpp
    src/ui/settings.cpp)
  target_compile_definitions(BlueLoader PRIVATE UNICODE _UNICODE NOMINMAX WIN32_LEAN_AND_MEAN)
  target_link_libraries(BlueLoader PRIVATE blueloader_core blueloader_imgui dcomp)
  set_target_properties(BlueLoader PROPERTIES CXX_EXTENSIONS OFF)
  blue_warnings(BlueLoader)
endif()

if(BUILD_TESTING)
  add_executable(blueloader_tests tests/core_tests.cpp)
  target_link_libraries(blueloader_tests PRIVATE blueloader_core)
  blue_warnings(blueloader_tests)
  add_test(NAME animation COMMAND blueloader_tests animation)
  add_test(NAME state COMMAND blueloader_tests state)
  add_test(NAME localization COMMAND blueloader_tests localization)
endif()
