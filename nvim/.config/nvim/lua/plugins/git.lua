return {
  {
    "NeogitOrg/neogit",
    cmd = "Neogit",
    keys = {
      {
        "<leader>gs",
        function()
          require("neogit").open()
        end,
        desc = "Git Status (Neogit)",
      },
    },
    dependencies = {
      "nvim-lua/plenary.nvim",
      "sindrets/diffview.nvim",
    },
    config = true, -- Using default config
  },
}
