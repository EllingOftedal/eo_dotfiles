-- Keymaps for navigation improvements
vim.keymap.set("n", "H", "^")
vim.keymap.set("n", "L", "$")
vim.keymap.set("n", "J", "<C-d>")
vim.keymap.set("n", "K", "<C-u>", { desc = "Scroll up (half page)" })
vim.keymap.set("i", "jj", function()
  local ok, cmp = pcall(require, "cmp")
  if ok and cmp.visible() then
    cmp.abort()
  end
  vim.api.nvim_feedkeys(vim.api.nvim_replace_termcodes("<Esc>", true, false, true), "n", false)
end, { desc = "Safe jj escape" })

-- Match tmux layout via <leader> bindings
vim.keymap.set("n", "<leader>-", "<cmd>split<cr>", { noremap = true, silent = true, desc = "Horizontal split" })
vim.keymap.set("n", "<leader>\\", "<cmd>vsplit<cr>", { noremap = true, silent = true, desc = "Vertical split" })

-- Leader-based actions
vim.keymap.set("n", "<leader>J", "J", { desc = "Join lines" })
vim.keymap.set("n", "<leader>k", vim.lsp.buf.hover, { desc = "LSP hover" })
vim.keymap.set("n", "<leader>ff", "<cmd>Telescope find_files<cr>", { desc = "Find files" })

-- Function Shortcuts
if vim.fn.has("wsl") == 1 then
  require("wsl")
end
require("custom.black_format").setup()
require("custom.yank_git_path")
require("custom.buffer_diagnostics_yank").setup()

vim.keymap.set("n", "<leader>yp", "<cmd>YankGitPath<CR>", {
  desc = "Yank file path from git root",
})
