
// ================================================================================
// Community links:
// - @imguisource_bot
// - @ImGui_Source_FIXNEY (ImGui Source)
// - @il2cpp_src (shit src 🧨)
// ================================================================================

#include "core/localization.hpp"
#include <iterator>
namespace blue {
namespace {
constexpr const char* strings[][languageCount] = {
    {"Starting the loader", "Iniciando o loader", "Запуск лаунчера", "正在启动加载器"}, // Starting
    {"Welcome back!", "Bem-vindo de volta!", "С возвращением!", "欢迎回来！"},          // Welcome
    {"Preparing local session...", "Preparando sessão local...", "Подготовка сеанса...",
     "正在准备本地会话…"}, // PreparingSession
    {"Good to see you, Local user!", "Bom ver você, Local user!", "Рады вас видеть!",
     "很高兴见到你！"},                                                          // Greeting
    {"Local user", "Usuário local", "Пользователь", "本地用户"},                 // LocalUser
    {"Lifetime", "Vitalícia", "Бессрочно", "终身"},                              // Lifetime
    {"Free version", "Versão gratuita", "Бесплатная версия", "免费版本"},        // FreeVersion
    {"Latest update", "Última atualização", "Последнее обновление", "最新更新"}, // LatestUpdate
    {"Version 1.0", "Versão 1.0", "Версия 1.0", "版本 1.0"},                     // Version
    {"Performance & Fixes", "Desempenho e correções", "Улучшения и исправления",
     "性能优化与修复"}, // Performance
    {"Preparing local demo...", "Preparando demonstração...", "Подготовка демо...",
     "正在准备本地演示…"}, // PreparingDemo
    {"Demo ready. No external process started.", "Demo pronta. Nenhum processo iniciado.",
     "Демо готово. Внешние процессы не запущены.", "演示已就绪，未启动外部进程。"}, // DemoReady
    {"Preview build", "Beta", "Бета-версия", "预览版本"},                           // PreviewBuild
    {"Stable build", "Estável", "Стабильная", "稳定版本"},                          // StableBuild
    {"Loading", "Aguarde", "Загрузка", "加载中"},                                   // Loading
    {"Launch", "Iniciar", "Запуск", "启动"},                                        // Launch
    {"Settings", "Configurações", "Настройки", "设置"},                             // Settings
    {"Personalize your loader", "Personalize seu loader", "Настройте лаунчер", "自定义加载器"}, // Personalize
    {"Vertical sync", "Sincronização vertical", "Вертикальная синхронизация", "垂直同步"}, // VerticalSync
    {"Smooth animations", "Animações suaves", "Плавные анимации", "平滑动画"},             // SmoothAnimations
    {"Synchronize presentation with display", "Sincroniza com a tela", "Синхронизация с экраном",
     "与屏幕刷新率同步"}, // VsyncHint
    {"Enable interface transitions", "Ativa transições da interface", "Включить переходы интерфейса",
     "启用界面过渡动画"},                 // AnimationsHint
    {"Done", "Fechar", "Готово", "完成"}, // Done
};
static_assert(std::size(strings) == static_cast<std::size_t>(Text::Count));
constexpr const char* languages[] = {"English", "PT-BR", "Русский", "中文"};
constexpr const char* names[] = {"Pegasus Remover 9000", "Backend"};
constexpr const char* tiers[] = {"", ""};
constexpr const char* plans[languageCount][productCount] = {
    {"Backend Replacer", "Backend For Bigfoot"},
    {"Backend Replacer", "Backend For Bigfoot"},
    {"Backend Replacer", "Backend For Bigfoot"},
    {"Backend Replacer", "Backend For Bigfoot"}};
constexpr const char* notes[languageCount][productCount][noteCount] = {
    {{"Pegasus Remover 9000 - Backend Replacer for BIGFOOT", "Self-hosted backend on 127.0.0.1", "Green dot = backend online"},
     {"Local backend server", "Runs on 0.0.0.0:8443,443,8085", "Start from Settings"}},
    {{"Pegasus Remover 9000 - Backend Replacer for BIGFOOT", "Self-hosted backend on 127.0.0.1", "Green dot = backend online"},
     {"Local backend server", "Runs on 0.0.0.0:8443,443,8085", "Start from Settings"}},
    {{"Pegasus Remover 9000 - Backend Replacer for BIGFOOT", "Self-hosted backend on 127.0.0.1", "Green dot = backend online"},
     {"Local backend server", "Runs on 0.0.0.0:8443,443,8085", "Start from Settings"}},
    {{"Pegasus Remover 9000 - Backend Replacer for BIGFOOT", "Self-hosted backend on 127.0.0.1", "Green dot = backend online"},
     {"Local backend server", "Runs on 0.0.0.0:8443,443,8085", "Start from Settings"}}};
int valid(int index, int count) noexcept {
    return index >= 0 && index < count ? index : 0;
}
} // namespace
const char* translate(int language, Text key) noexcept {
    return strings[valid(static_cast<int>(key), static_cast<int>(Text::Count))]
                  [valid(language, languageCount)];
}
const char* languageName(int language) noexcept {
    return languages[valid(language, languageCount)];
}
const char* productName(int product) noexcept {
    return names[valid(product, productCount)];
}
const char* productTier(int product) noexcept {
    return tiers[valid(product, productCount)];
}
const char* productPlan(int language, int product) noexcept {
    return plans[valid(language, languageCount)][valid(product, productCount)];
}
const char* productNote(int language, int product, int note) noexcept {
    return notes[valid(language, languageCount)][valid(product, productCount)][valid(note, noteCount)];
}
void forEachLocalizedString(void (*visit)(const char*, void*), void* userData) {
    if (!visit)
        return;
    for (const auto& row : strings)
        for (const char* value : row)
            visit(value, userData);
    for (const char* name : languages)
        visit(name, userData);
    for (const auto& row : plans)
        for (const char* value : row)
            visit(value, userData);
    for (const auto& language : notes)
        for (const auto& product : language)
            for (const char* note : product)
                visit(note, userData);
}
} // namespace blue
