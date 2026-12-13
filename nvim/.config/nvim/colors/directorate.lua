-- The Directorate colourscheme. Every highlight group is defined by role in
-- lua/theme/groups/; the colour values come from the generated lua/theme/palette.lua.
vim.cmd.highlight("clear")
vim.g.colors_name = "directorate"
require("theme.scheme").load()
