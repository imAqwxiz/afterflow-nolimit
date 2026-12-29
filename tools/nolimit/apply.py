#!/usr/bin/env python3
"""Apply the no-limit changes to a clean upstream Afterflow tree.
Run from the repo root. Writes nothing unless every edit matches."""
import json, sys

MINE = "imAqwxiz/afterflow-nolimit"
RAW = f"https://raw.githubusercontent.com/{MINE}/refs/heads/main/version.txt"
REL = f"https://github.com/{MINE}/releases"
ASSET = f"{REL}/latest/download/afterflow.prsevend.geode"

def load(path):
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    return text.replace("\r\n", "\n"), "\r\n" in text

def edit(text, old, new, count=1):
    found = text.count(old)
    if found != count:
        sys.exit(f"patch failed: expected {count} of {old!r}, found {found}")
    return text.replace(old, new)

def constant(text, name, value):
    start = text.find(f"constexpr char const* {name} =")
    if start < 0:
        sys.exit(f"patch failed: {name} not found")
    end = text.index('";', start) + 2
    return text[:start] + f'constexpr char const* {name} = "{value}";' + text[end:]

cpp, cpp_crlf = load("src/main.cpp")

# tick limit and horizon
cpp = edit(cpp, "CUSTOM_TICKS_MAX = 240;", "CUSTOM_TICKS_MAX = 999000000;")
cpp = edit(cpp, "return std::max(1, static_cast<int>(std::lround(ticksAt240Hz * stepScale())));",
    "return static_cast<int>(std::clamp(std::llround(ticksAt240Hz * static_cast<double>(stepScale())), 1LL, 2000000000LL));")
cpp = edit(cpp, "int totalTicks = std::min(delayTicks + horizonTicks, 4096);", "int totalTicks = delayTicks + horizonTicks;")
cpp = edit(cpp, "tickInput->setMaxCharCount(3);", "tickInput->setMaxCharCount(9);")
a, b = cpp.index("void loadModeTicks()"), cpp.index("void saveModeTicks()")
cpp = cpp[:a] + edit(cpp[a:b], "value <= 100000)", "value <= 99999999)") + cpp[b:]

# button size
cpp = edit(cpp, "    bool showGameFloatingButton() {", """    float mobileButtonSize() {
        return std::clamp(static_cast<float>(Mod::get()->getSettingValue<double>("mobile-button-size")), 0.4f, 1.5f);
    }

    bool showGameFloatingButton() {""")
cpp = edit(cpp, "m_launcherScale = std::clamp(getUIPanelScale(), 0.75f, 1.25f);",
    "m_launcherScale = std::clamp(getUIPanelScale(), 0.75f, 1.25f) * mobileButtonSize();")
cpp = edit(cpp, "float size = 54.f;\n        CCPoint fallback;", "float size = 54.f * mobileButtonSize();\n        CCPoint fallback;")
cpp = edit(cpp, "size = std::clamp(std::min(width, height) * 0.9f, 44.f, 64.f);",
    "size = std::clamp(std::min(width, height) * 0.9f, 44.f, 64.f) * mobileButtonSize();")
cpp = edit(cpp, "    // the whole deck is built with the strings of the active language", """    static auto buttonSizeListener = listenForSettingChanges<double>("mobile-button-size", [](double) {
        if (auto* overlay = activeAfterflowOverlay()) {
            overlay->queueRebuildDeck();
        }
    });
    // the whole deck is built with the strings of the active language""")
cpp = edit(cpp, "(void)pauseButtonListener;", "(void)pauseButtonListener;\n    (void)buttonSizeListener;")

# updater: only ever look at this repo, including the fallback site
cpp = constant(cpp, "VERSION_URL", RAW)
cpp = constant(cpp, "RELEASE_URL_PREFIX", REL + "/tag/")
cpp = constant(cpp, "UPDATE_ASSET_URL", ASSET)
cpp = constant(cpp, "SITE_URL", REL)
cpp = constant(cpp, "SITE_VERSION_URL", RAW)
cpp = constant(cpp, "SITE_ASSET_URL", ASSET)

mod, mod_crlf = load("mod.json")
mod = edit(mod, '    "mobile-floating-button-in-game": {', """    "mobile-button-size": {
      "type": "float",
      "name": "af button size",
      "description": "size of the af button in game and in the pause menu. the pause menu one updates the next time you pause",
      "default": 1.0,
      "min": 0.4,
      "max": 1.5,
      "control": { "slider": true, "slider-step": 0.05 },
      "platforms": ["android", "ios"]
    },
    "mobile-floating-button-in-game": {""")
json.loads(mod)

for path, text, crlf in (("src/main.cpp", cpp, cpp_crlf), ("mod.json", mod, mod_crlf)):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text.replace("\n", "\r\n") if crlf else text)
print("no-limit changes applied")
