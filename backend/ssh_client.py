"""Small, password-safe Paramiko wrapper used by the disk collector."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import paramiko


def _redact(text: str, password: str) -> str:
    """Replace every exact occurrence of *password* in *text*.

    An empty password is deliberately left alone; replacing it would insert
    markers between every character in otherwise harmless output.
    """

    if not password:
        return text
    return text.replace(password, "***")


def _decode(stream: Any) -> str:
    """Read a Paramiko stream without allowing a malformed byte to escape."""

    value = stream.read()
    if isinstance(value, bytes):
        return value.decode(errors="replace")
    return str(value)


@dataclass(frozen=True)
class CommandResult:
    """Sanitized result of a remote command."""

    stdout: str
    stderr: str
    exit_code: int


class SshSessionError(RuntimeError):
    """A connection or command failure with credentials removed."""


class SshSession:
    """Context-managed SSH session for ordinary and sudo commands."""

    def __init__(self, host: str, port: int, username: str, password: str) -> None:
        if not host.strip():
            raise ValueError("host 不能为空")
        if not username.strip():
            raise ValueError("username 不能为空")
        if not 1 <= port <= 65535:
            raise ValueError("port 必须在 1 到 65535 之间")
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self._client: paramiko.SSHClient | None = None

    def connect(self) -> None:
        """Connect using the verified non-agent, non-key login flow."""

        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            client.connect(
                self.host,
                port=self.port,
                username=self.username,
                password=self.password,
                timeout=10,
                banner_timeout=10,
                auth_timeout=10,
                look_for_keys=False,
                allow_agent=False,
            )
        except Exception as exc:
            client.close()
            message = _redact(str(exc), self.password)
            raise SshSessionError(f"SSH 连接失败: {message}") from None
        self._client = client

    def close(self) -> None:
        """Close the underlying SSH client, if it was opened."""

        if self._client is not None:
            self._client.close()
            self._client = None

    def __enter__(self) -> "SshSession":
        self.connect()
        return self

    def __exit__(self, exc_type: Any, exc_value: Any, traceback: Any) -> None:
        self.close()

    def _require_client(self) -> paramiko.SSHClient:
        if self._client is None:
            raise SshSessionError("SSH 尚未连接")
        return self._client

    def run(self, command: str, timeout: float = 30) -> CommandResult:
        """Run a normal remote command and return sanitized output."""

        if timeout <= 0:
            raise ValueError("timeout 必须大于 0")
        try:
            _, stdout, stderr = self._require_client().exec_command(
                command, timeout=timeout
            )
            stdout.channel.settimeout(timeout)
            stderr.channel.settimeout(timeout)
            out = _decode(stdout)
            err = _decode(stderr)
            code = stdout.channel.recv_exit_status()
            return CommandResult(
                _redact(out, self.password), _redact(err, self.password), code
            )
        except Exception as exc:
            raise SshSessionError(
                f"SSH 命令执行失败: {_redact(str(exc), self.password)}"
            ) from None

    def run_sudo(self, command: str, timeout: float = 30) -> CommandResult:
        """Run a command through sudo, writing the password to its PTY stdin."""

        if timeout <= 0:
            raise ValueError("timeout 必须大于 0")
        full_command = f"sudo -S -p '' {command}"
        try:
            stdin, stdout, stderr = self._require_client().exec_command(
                full_command, timeout=timeout, get_pty=True
            )
            stdin.write(self.password + "\n")
            stdin.flush()
            stdout.channel.settimeout(timeout)
            stderr.channel.settimeout(timeout)
            out = _decode(stdout)
            err = _decode(stderr)
            code = stdout.channel.recv_exit_status()
            return CommandResult(
                _redact(out, self.password), _redact(err, self.password), code
            )
        except Exception as exc:
            raise SshSessionError(
                f"sudo 命令执行失败: {_redact(str(exc), self.password)}"
            ) from None
