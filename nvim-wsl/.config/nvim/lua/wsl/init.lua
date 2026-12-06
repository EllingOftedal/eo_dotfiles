-- WSL-only modules. Loaded from config/keymaps.lua when has("wsl").
-- gen_pyrightconfig.lua is a standalone script, not loaded here.
require("wsl.run_arcpy").setup()
require("wsl.update_arcpy").setup()
