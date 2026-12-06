return {
  {
    "iamcco/markdown-preview.nvim",
    ft = { "markdown" },
    build = function()
      vim.fn["mkdp#util#install"]()
    end,
    cmd = { "MarkdownPreview", "MarkdownPreviewStop", "MarkdownPreviewToggle" },
    init = function()
      vim.g.mkdp_auto_start = 0
      vim.g.mkdp_auto_close = 1
      vim.g.mkdp_refresh_slow = 0

      -- show URL in :messages
      vim.g.mkdp_echo_preview_url = 1

      -- WSL: open via wslview (Windows browser). Elsewhere: plugin default.
      if vim.fn.has("wsl") == 1 then
        vim.g.mkdp_browser = "" -- disable builtin opener
        vim.cmd([[
          function! MkdpOpenWithWslview(url)
            call jobstart(['/usr/bin/wslview', a:url])
          endfunction
        ]])
        vim.g.mkdp_browserfunc = "MkdpOpenWithWslview"
      end
    end,
  },
}
