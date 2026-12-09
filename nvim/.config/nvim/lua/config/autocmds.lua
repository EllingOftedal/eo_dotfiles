-- Autocmds are automatically loaded on the VeryLazy event
-- Default autocmds that are always set: https://github.com/LazyVim/LazyVim/blob/main/lua/lazyvim/config/autocmds.lua
--
-- Add any additional autocmds here
-- with `vim.api.nvim_create_autocmd`
--
-- Or remove existing autocmds by their group name (which is prefixed with `lazyvim_` for the defaults)
-- e.g. vim.api.nvim_del_augroup_by_name("lazyvim_wrap_spell")
--
-- TEMPORARY: WSL crash investigation — log why nvim exited
-- TEMPORARY: WSL crash investigation — log why nvim exited
if vim.fn.has("wsl") == 1 then
  vim.api.nvim_create_autocmd("VimLeavePre", {
    callback = function()
      local dir = vim.fn.expand("~/log")
      vim.fn.mkdir(dir, "p")
      local f = io.open(dir .. "/nvim-exit.log", "a")
      if f then
        f:write(("%s dying=%s pid=%d\n"):format(os.date("%FT%T"), tostring(vim.v.dying), vim.fn.getpid()))
        f:close()
      end
    end,
  })
end

-- Directorate theme: terminal buffers follow the palette, and `:ThemeReload` re-applies it
-- after `python -m theme render` has rewritten lua/theme/palette.lua.
vim.api.nvim_create_autocmd("ColorScheme", {
  group = vim.api.nvim_create_augroup("directorate_theme", { clear = true }),
  callback = function()
    require("theme").set_terminal_colours()
  end,
})
-- This file loads after the colourscheme has been applied, so set them once now too.
require("theme").set_terminal_colours()
vim.api.nvim_create_user_command("ThemeReload", function()
  require("theme").reload()
end, { desc = "Re-read the generated palette and re-apply the colourscheme" })
vim.api.nvim_create_user_command("ThemeToggleParameterUsages", function()
  vim.g.directorate_parameter_usages = not vim.g.directorate_parameter_usages
  require("theme").reload()
  vim.notify("parameter usages in bodies: " .. (vim.g.directorate_parameter_usages and "mauve italic" or "plain fg"))
end, { desc = "Compare the two parameter-usage styles" })
vim.api.nvim_create_user_command("ThemeToggleFieldItalics", function()
  vim.g.directorate_field_upright = not vim.g.directorate_field_upright
  require("theme").reload()
  vim.notify("field declarations: mauve " .. (vim.g.directorate_field_upright and "upright" or "italic"))
end, { desc = "Compare italic and upright field declarations" })
