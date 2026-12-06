return {
  "stevearc/conform.nvim",
  opts = {
    formatters_by_ft = {
      python = function(bufnr)
        local name = vim.api.nvim_buf_get_name(bufnr)
        local legacy = name:match("/tests_legacy/") or name:match("/generalization/") or name:match("/custom_tools/")
        -- add the other legacy package directories here
        if legacy then
          return { "black" }
        end
        return { "ruff_organize_imports", "ruff_format" }
      end,
    },
    formatters = {
      -- Use the project's pinned copies, not whatever is first on PATH.
      ruff_format = { command = "./.venv/bin/ruff" },
      ruff_organize_imports = { command = "./.venv/bin/ruff" },
      black = { command = "./.venv/bin/black" },
    },
  },
}
