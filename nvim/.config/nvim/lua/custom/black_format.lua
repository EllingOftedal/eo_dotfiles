local M = {}

function M.setup()
  vim.api.nvim_create_user_command("Black", function()
    vim.cmd("!black .")
  end, {})
end

return M
