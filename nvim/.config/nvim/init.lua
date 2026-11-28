-- Based on the official NvChad starter: https://github.com/NvChad/starter
vim.g.base46_cache = vim.fn.stdpath("data") .. "/base46/"
vim.g.mapleader = " "

local lazypath = vim.fn.stdpath("data") .. "/lazy/lazy.nvim"
if not vim.uv.fs_stat(lazypath) then
  local output = vim.fn.system({
    "git", "clone", "--filter=blob:none", "--branch=stable",
    "https://github.com/folke/lazy.nvim.git", lazypath,
  })
  if vim.v.shell_error ~= 0 then
    error("Could not install lazy.nvim:\n" .. output)
  end
end
vim.opt.rtp:prepend(lazypath)

require("lazy").setup({
  { "NvChad/NvChad", branch = "v2.5", lazy = false, import = "nvchad.plugins" },
  { import = "plugins" },
}, {
  defaults = { lazy = true },
  install = { colorscheme = { "nvchad" } },
  performance = { rtp = { disabled_plugins = { "netrwPlugin" } } },
})

dofile(vim.g.base46_cache .. "defaults")
dofile(vim.g.base46_cache .. "statusline")

require("nvchad.options")
require("nvchad.autocmds")
vim.schedule(function()
  require("nvchad.mappings")
end)

vim.api.nvim_create_autocmd("TextYankPost", {
  group = vim.api.nvim_create_augroup("HighlightYank", { clear = true }),
  callback = function()
    vim.hl.on_yank()
  end,
})
