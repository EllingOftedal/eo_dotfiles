return {
  "akinsho/bufferline.nvim",
  opts = function(_, opts)
    opts.options = opts.options or {}
    opts.options.numbers = "ordinal"
    -- Role colours instead of catppuccin's bufferline theme (lua/theme/init.lua).
    -- Read at start-up: after a palette change, restart Neovim to update the buffer line.
    opts.highlights = require("theme").bufferline_highlights()
  end,

  keys = (function()
    local keys = {}
    for i = 1, 9 do
      keys[#keys + 1] = {
        "<leader>" .. i,
        function()
          vim.cmd("BufferLineGoToBuffer " .. i)
        end,
        desc = "Go to buffer " .. i,
      }
    end
    return keys
  end)(),
}
