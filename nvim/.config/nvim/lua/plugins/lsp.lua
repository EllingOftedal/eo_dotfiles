return {
  {
    "neovim/nvim-lspconfig",
    dependencies = {
      "mason-org/mason-lspconfig.nvim",
    },

    -- no init() here – remove the deprecated keymap getter usage

    opts = function(_, opts)
      opts.servers = opts.servers or {}

      -- Global keys for all LSPs (new API)
      opts.servers["*"] = vim.tbl_deep_extend("force", opts.servers["*"] or {}, {
        keys = {
          -- Keep your hover on <leader>k (since you use K for scrolling)
          {
            "<leader>k",
            function()
              vim.lsp.buf.hover()
            end,
            desc = "LSP Hover",
          },

          -- Definitions / references
          {
            "gd",
            function()
              vim.lsp.buf.definition()
            end,
            desc = "Goto Definition",
            has = "definition",
          },
          {
            "gr",
            function()
              require("telescope.builtin").lsp_references({ include_declaration = false })
            end,
            desc = "References",
            has = "references",
          },
        },
      })

      -- Pyright settings (no direct lspconfig.setup call)
      opts.servers.pyright = vim.tbl_deep_extend("force", opts.servers.pyright or {}, {
        root_dir = function(bufnr, on_dir)
          on_dir(vim.fs.root(bufnr, { ".git" }))
        end,
        -- Default to the project's own .venv, resolved per root so each git worktree
        -- gets its own interpreter. An explicit python.pythonPath is left alone.
        -- Settings are changed in place: the client keeps a reference to this table
        -- from before before_init runs, so a replacement table never reaches the server.
        before_init = function(_, config)
          local root, settings = config.root_dir, config.settings
          if not root or not settings then
            return
          end
          settings.python = settings.python or {}
          if settings.python.pythonPath ~= nil then
            return
          end
          local rel = vim.fn.has("win32") == 1 and "/.venv/Scripts/python.exe" or "/.venv/bin/python"
          if vim.uv.fs_stat(root .. rel) then
            settings.python.pythonPath = root .. rel
          end
        end,
        settings = {
          python = {
            analysis = {
              typeCheckingMode = "basic",
              reportMissingImports = true,
              reportMissingModuleSource = true,
              useLibraryCodeForTypes = true,
              stubPath = vim.fn.expand("~/.nvim_stub_overrides"),
            },
          },
        },
      })

      -- If you still want your “restart on new file” logic, keep it as-is:
      vim.api.nvim_create_autocmd("BufWritePost", {
        pattern = "*",
        callback = function(args)
          local file_path = vim.api.nvim_buf_get_name(args.buf)
          if vim.fn.filereadable(file_path) == 1 and vim.fn.getfsize(file_path) < 200 then
            vim.schedule(function()
              vim.cmd("LspRestart")
            end)
          end
        end,
        desc = "Restart LSP when a new file is written",
      })
    end,
  },
}
