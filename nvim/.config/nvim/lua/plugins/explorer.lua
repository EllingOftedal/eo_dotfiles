-- File explorer colours (snacks.nvim explorer, icons from mini.icons).
-- Roles are applied through the Theme* groups defined in lua/theme/init.lua:
--   directories and their icons: accent_primary; the project root: accent_primary bold;
--   special directories (name and icon): type; files keep their own look.
-- The explorer has no option for a highlight per directory name. Its file formatter does
-- honour `item.filename_hl`, so the formatter is wrapped to set it. A git status highlight
-- is set after this wrapper runs, so a real status still wins over the directory colour.

-- Directory names that get the `type` colour. Matched exactly, case included.
-- Override with `vim.g.directorate_special_directories = { "src", ... }` before plugins load.
local default_special_directories = { "src", "tests", "docs", ".github" }

local function special_directories()
  local names = {}
  for _, name in ipairs(vim.g.directorate_special_directories or default_special_directories) do
    names[name] = true
  end
  return names
end

local function basename(path)
  return vim.fs.basename((path:gsub("/+$", "")))
end

return {
  {
    "folke/snacks.nvim",
    opts = function(_, opts)
      local special = special_directories()
      opts.picker = opts.picker or {}
      opts.picker.sources = opts.picker.sources or {}
      opts.picker.sources.explorer = opts.picker.sources.explorer or {}
      opts.picker.sources.explorer.format = function(item, picker)
        if item.dir and item.file then
          if not item.parent then
            item.filename_hl = "ThemeRootDirectory"
          elseif special[basename(item.file)] then
            item.filename_hl = "ThemeSpecialDirectory"
          end
        end
        return require("snacks").picker.format.file(item, picker)
      end
    end,
  },
  {
    "nvim-mini/mini.icons",
    opts = function(_, opts)
      -- Every directory icon is one colour; mini.icons otherwise gives named directories
      -- (`lua`, `.git`, `tests`, ...) a colour each. Glyphs are kept.
      local special = special_directories()
      opts.default = opts.default or {}
      opts.default.directory = { hl = "ThemeDirectoryIcon" }
      opts.directory = opts.directory or {}
      -- Guarded: if the list is unavailable, named directories keep mini.icons' colours.
      local listed, names = pcall(function()
        return require("mini.icons").list("directory")
      end)
      for _, name in ipairs(listed and type(names) == "table" and names or {}) do
        opts.directory[name] = { hl = "ThemeDirectoryIcon" }
      end
      for name in pairs(special) do
        opts.directory[name] = { hl = "ThemeSpecialDirectory" }
      end
    end,
  },
}
