local M = {}

-- =============================================================
-- USER CONFIG -- edit here, no args needed at runtime
-- =============================================================

-- Canonical config.py source on the WSL side.
-- Set to nil to skip config injection entirely.
-- A leading "~" is expanded against $HOME.
local CONFIG_SRC_WSL = "~/ag_shared/.env"

-- Where the config lands inside the Windows-side project mirror,
-- relative to the project root. Use forward slashes; they get
-- normalized for cmd.exe.
local CONFIG_DEST_REL = ".env"

-- =============================================================

local function sys_trim(s)
  return (s or ""):gsub("%s+$", "")
end

local function capture(cmd)
  local f = io.popen(cmd)
  if not f then
    return nil
  end
  local out = f:read("*a")
  f:close()
  return sys_trim(out)
end

local function expand_home(p)
  if not p then
    return nil
  end
  if p:sub(1, 1) == "~" then
    return (os.getenv("HOME") or "") .. p:sub(2)
  end
  return p
end

function M.setup()
  vim.api.nvim_create_user_command("RunArc", function(opts)
    local env = require("wsl.env_info")
    local username = env.WINDOWS_USER

    -- 1) Current buffer file (this is the script to run)
    local abs_file = vim.fn.expand("%:p")
    if not abs_file or abs_file == "" then
      print("No file in current buffer.")
      return
    end
    local file_dir = vim.fn.fnamemodify(abs_file, ":h")

    -- 2) Resolve repo root for THIS FILE (buffer-scoped)
    local repo_root = capture(string.format("git -C %q rev-parse --show-toplevel", file_dir))
    if not repo_root or repo_root == "" then
      print("Buffer is not inside a Git repository: " .. abs_file)
      return
    end

    -- 3) Worktree folder name becomes the Windows mirror folder
    local project_name = repo_root:match("([^/]+)$") or "repo"

    -- 4) Sanity check: file must lie under repo_root
    if abs_file:sub(1, #repo_root) ~= repo_root then
      print(("Current buffer is not under the repo root.\nFile: %s\nRoot: %s"):format(abs_file, repo_root))
      return
    end

    -- 5) Windows path to repo root
    local src_path = capture(string.format("wslpath -w %q", repo_root))
    if not src_path or src_path == "" then
      print("Failed to resolve Windows path for repo root (wslpath).")
      return
    end

    -- 6) Repo-relative path for the file to run
    local rel_posix = abs_file:sub(#repo_root + 2) -- drop "<root>/"
    local rel_win = rel_posix:gsub("/", "\\")

    -- 7) Canonical config injection (driven by USER CONFIG at top of file)
    local config_src_wsl = expand_home(CONFIG_SRC_WSL)
    local config_src_win = ""
    if config_src_wsl then
      local cfg = io.open(config_src_wsl, "r")
      if cfg then
        cfg:close()
        config_src_win = capture(string.format("wslpath -w %q", config_src_wsl)) or ""
      end
    end
    local config_dest_rel = CONFIG_DEST_REL or ".env"

    -- 8) Ensure Windows-side scripts exist & write run_arcpy.bat from template
    local copy_script = string.format("C:\\Users\\%s\\shell_scripts\\copy_project_to_win.bat", username)
    local run_script = string.format("C:\\Users\\%s\\shell_scripts\\run_arcpy.bat", username)
    os.execute(string.format("mkdir -p /mnt/c/Users/%s/shell_scripts", username))

    local bat_template_path = os.getenv("HOME") .. "/shell_scripts/run_arcpy.bat"
    local f = io.open(bat_template_path, "r")
    if not f then
      print("Failed to read run_arcpy.bat template at " .. bat_template_path)
      return
    end
    local contents = f:read("*a")
    f:close()
    contents = contents:gsub("{{PROJECT_NAME}}", project_name)

    local out_path = string.format("/mnt/c/Users/%s/shell_scripts/run_arcpy.bat", username)
    local out = io.open(out_path, "w")
    if not out then
      print("Failed to write processed run_arcpy.bat to " .. out_path)
      return
    end
    out:write(contents)
    out:close()

    -- 9) Copy copy_project_to_win.bat
    os.execute(string.format("cp ~/shell_scripts/copy_project_to_win.bat /mnt/c/Users/%s/shell_scripts/", username))

    -- 10) Save & launch Windows copy + run
    vim.cmd("wa")
    local cmd = string.format(
      [[cmd.exe /c start "" /D "C:\Users\%s" cmd.exe /k "%s %q %q %q %q && %s %s %s"]],
      username,
      copy_script, -- %1
      src_path, -- %1: SRC (Windows path to this worktree root)
      project_name, -- %2: PROJECT_NAME (mirror folder name)
      config_src_win, -- %3: CONFIG_SRC (Windows path) or ""
      config_dest_rel, -- %4: CONFIG_DEST_REL ("config.py" or nested path)
      run_script, -- then run
      rel_win, -- repo-relative script to execute
      opts.args -- extra arguments for the script, passed through as typed
    )
    os.execute(string.format("nohup %s > /dev/null 2>&1 &", cmd))
    vim.cmd("redraw")
  end, { nargs = "*" })

  vim.api.nvim_create_user_command("StopArc", function()
    local env = require("wsl.env_info")
    local username = env.WINDOWS_USER

    local cmd = string.format('cmd.exe /c taskkill /F /FI "USERNAME eq %s" /IM python.exe', username)

    -- vim.fn.system captures stdout+stderr into a Lua string;
    -- nothing is written to the UI.
    local output = vim.fn.system(cmd)
    local exit_code = vim.v.shell_error

    if exit_code == 0 then
      vim.notify("Killed python.exe under " .. username, vim.log.levels.INFO, { title = "StopArc" })
    else
      vim.notify(
        ("taskkill failed (exit %d)\n%s"):format(exit_code, output),
        vim.log.levels.WARN,
        { title = "StopArc" }
      )
    end
  end, { desc = "Force kill ArcPy python.exe process on Windows" })
end

return M
