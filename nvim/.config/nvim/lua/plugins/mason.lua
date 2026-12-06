return {
  "mason-org/mason.nvim",
  opts = {
    -- Mason's tools go last on Neovim's PATH, so an active project venv wins.
    PATH = "append",
    ensure_installed = {
      -- Formatters & linters
      "black",
      "ruff",
      "mypy",
      "isort",
      "markdownlint",
      "yamllint",
      "vale",

      -- LSPs
      "pyright",
      "bash-language-server",
      "yaml-language-server",
      "marksman", -- for Markdown

      -- Formatters
      "shfmt",
    },
  },
}
