-- lua/custom/buffer_diagnostics_yank.lua
local M = {}

function M.setup()
  vim.api.nvim_create_user_command("DiagnosticsYank", function()
    local diagnostics = vim.diagnostic.get(0)
    if #diagnostics == 0 then
      vim.notify("No diagnostics in buffer", vim.log.levels.INFO)
      return
    end

    local bufname = vim.api.nvim_buf_get_name(0)
    local lines = { bufname, string.rep("-", #bufname) }

    table.sort(diagnostics, function(a, b)
      if a.lnum == b.lnum then
        return a.col < b.col
      end
      return a.lnum < b.lnum
    end)

    for _, d in ipairs(diagnostics) do
      local severity = vim.diagnostic.severity[d.severity]
      local source = d.source and ("[" .. d.source .. "]") or ""
      local code = d.code and ("(" .. tostring(d.code) .. ")") or ""
      table.insert(lines, string.format("%d:%d %s %s%s %s", d.lnum + 1, d.col + 1, severity, source, code, d.message))
    end

    local text = table.concat(lines, "\n")
    vim.fn.setreg("+", text)
    vim.notify(string.format("Yanked %d diagnostics", #diagnostics), vim.log.levels.INFO)
  end, { desc = "Yank all buffer diagnostics to clipboard" })
end

return M
