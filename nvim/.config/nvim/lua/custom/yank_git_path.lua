local function yank_git_relative_path()
  local file_path = vim.api.nvim_buf_get_name(0)

  if file_path == "" then
    vim.notify("Current buffer has no file path", vim.log.levels.WARN)
    return
  end

  local file_dir = vim.fn.fnamemodify(file_path, ":h")
  local git_root = vim.fn.systemlist("git -C " .. vim.fn.shellescape(file_dir) .. " rev-parse --show-toplevel")[1]

  if not git_root or git_root == "" then
    vim.notify("Current file is not inside a git repository", vim.log.levels.WARN)
    return
  end

  local relative_path = file_path:sub(#git_root + 2)

  vim.fn.setreg("+", relative_path)
  vim.notify("Copied: " .. relative_path)
end

vim.api.nvim_create_user_command("YankGitPath", yank_git_relative_path, {})
