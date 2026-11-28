return {
  {
    "MeanderingProgrammer/render-markdown.nvim",
    ft = "markdown",
    dependencies = { "nvim-tree/nvim-web-devicons" },
    opts = {},
  },
  {
    "nvim-treesitter/nvim-treesitter",
    branch = "main",
    lazy = false,
    build = ":TSUpdate",
    opts = function()
      -- Load NvChad's syntax colors, but use Neovim's bundled parsers and queries.
      -- Additional languages can be installed explicitly with :TSInstall.
      require("nvchad.configs.treesitter")
      return {}
    end,
  },
}
