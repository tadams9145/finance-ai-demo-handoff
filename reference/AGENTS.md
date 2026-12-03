# Global Workstation Safety Boundaries

## Managed Endpoint

This is an enterprise-managed workstation. Prefer temporary, observable,
session-owned development processes over operating-system persistence.

## Persistence and Background Services

- Do not invoke `launchctl` or create, load, submit, bootstrap, modify, or remove
  macOS LaunchAgents or LaunchDaemons.
- Do not create login items, cron jobs, scheduled tasks, or other operating-system
  persistence mechanisms.
- Do not bypass these restrictions by wrapping commands in `zsh -c`, `bash -c`,
  scripts, aliases, subprocesses, AppleScript, or another executable.
- Do not use `nohup`, `disown`, `setsid`, `screen`, or `tmux` to keep a development
  service running after its controlling task or terminal ends without explicit
  user approval.
- These restrictions apply even when a tool, sandbox, or permission setting would
  technically allow the command.

## Safe Local Development Servers

- Run local development servers in the foreground inside a dedicated terminal or
  managed execution session.
- Bind development services to `127.0.0.1` or `localhost` unless the user
  explicitly approves external network exposure.
- Use explicit ports and report the command, port, and working directory.
- Keep the controlling execution session available so the process can be stopped
  normally.
- When testing finishes, stop processes started by the task and verify that their
  listening ports have closed.
- Do not register development servers with launchd or another service manager.
- Do not silently leave development servers running after reporting completion.

## Approval Exception

If a task genuinely requires persistence or detached execution, stop before
running it and request approval. Provide:

1. The exact command and executable.
2. The service label, port, and working directory.
3. The business or technical reason.
4. How long the process will remain active.
5. The shutdown and cleanup procedure.

Approval for running a local application does not imply approval to register it
as an operating-system service.
