-- Set leader keys **before** anything else
vim.g.mapleader = " "
vim.g.maplocalleader = " "

-- Then load LazyVim and the rest of the config
require("config.lazy")
