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
