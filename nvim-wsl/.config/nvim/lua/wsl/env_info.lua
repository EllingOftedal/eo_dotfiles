local function read_env_file(path)
  local env = {}
  local file, err = io.open(path, "r")
  if not file then
    print("[env_info] Failed to open file: " .. (err or "unknown error"))
    return env
  end

  for line in file:lines() do
    line = line:gsub("\r", "")
    local key, val = line:match("^([A-Z_]+)%s*=%s*(.+)$")
    if key and val then
      env[key] = val
    else
      print("[env_info] Warning: malformed line skipped ->", line)
    end
  end

  file:close()
  return env
end

return read_env_file(os.getenv("HOME") .. "/.local_env_info")
