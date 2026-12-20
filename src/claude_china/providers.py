from dataclasses import dataclass
from typing import Mapping, Tuple


@dataclass(frozen=True)
class ProviderSpec:
    id: str
    display: str
    command: str
    official_base_url: str
    env: Mapping[str, str]
    secret_field: str
    config_dir_env: str = ""
    auth_modes: Tuple[str, ...] = ("api", "login")
    npm_package: str = ""
    desktop_app_id: str = ""
    history_home: str = ""
    resume_prefix: Tuple[str, ...] = ()
    managed_env: Tuple[str, ...] = ()
    native_upgrade: str = ""
    settings_provider: str = ""
    agent_purge_harness: str = ""
    cli_alias: str = ""
    isolated_api_home: bool = False
    default_model: str = ""
    npm_tag: str = ""
    keyring_login: bool = False

    @property
    def npm_install_spec(self) -> str:
        return f"{self.npm_package}@{self.npm_tag}" if self.npm_tag else self.npm_package


PROVIDERS = (
    ProviderSpec(
        id="claude",
        display="Claude Code",
        command="claude",
        official_base_url="https://api.anthropic.com",
        env={"ANTHROPIC_BASE_URL": "base_url", "ANTHROPIC_AUTH_TOKEN": "token"},
        secret_field="token",
        config_dir_env="CLAUDE_CONFIG_DIR",
        npm_package="@anthropic-ai/claude-code",
        desktop_app_id="claude",
        history_home=".claude",
        resume_prefix=("--resume",),
        agent_purge_harness="claude",
    ),
    ProviderSpec(
        id="grok",
        display="Grok CLI",
        command="grok",
        official_base_url="https://api.x.ai/v1",
        env={"GROK_CLI_CHAT_PROXY_BASE_URL": "base_url", "XAI_API_KEY": "api_key"},
        secret_field="api_key",
        config_dir_env="GROK_HOME",
        npm_package="@xai-official/grok",
        desktop_app_id="grok-bot",
        history_home=".grok",
        resume_prefix=("--resume",),
        agent_purge_harness="grok",
    ),
    ProviderSpec(
        id="codex",
        display="Codex CLI",
        command="codex",
        official_base_url="https://api.openai.com/v1",
        env={"OPENAI_BASE_URL": "base_url", "OPENAI_API_KEY": "api_key"},
        secret_field="api_key",
        config_dir_env="CODEX_HOME",
        npm_package="@openai/codex",
        desktop_app_id="codex",
        history_home=".codex",
        resume_prefix=("resume",),
        managed_env=("CODEX_API_KEY", "CODEX_ACCESS_TOKEN",
                     "OPENAI_FEDERATION_RULE_ID", "OPENAI_IDENTITY_TOKEN_FILE"),
        agent_purge_harness="codex",
    ),
    ProviderSpec(
        id="antigravity",
        display="Antigravity CLI",
        command="agy",
        official_base_url="",
        env={"GOOGLE_GEMINI_BASE_URL": "base_url", "GEMINI_API_KEY": "api_key"},
        secret_field="api_key",
        keyring_login=True,
        desktop_app_id="antigravity",
        managed_env=("AGY_ADC_AUTH",),
        native_upgrade="https://antigravity.google/cli/install",
        settings_provider="gemini",
        agent_purge_harness="antigravity",
    ),
    ProviderSpec(
        id="deepseek",
        display="DeepSeek Harness",
        command="dsh",
        official_base_url="",
        env={"DEEPSEEK_BASE_URL": "base_url", "DEEPSEEK_API_KEY": "api_key"},
        secret_field="api_key",
        config_dir_env="DSH_HOME",
        npm_package="@deepseek-ai/dsh",
        npm_tag="latest",
        desktop_app_id="deepseek",
        isolated_api_home=True,
    ),
    ProviderSpec(
        id="kimi",
        display="Kimi Code CLI",
        command="kimi",
        official_base_url="https://api.kimi.com/coding/v1",
        env={"KIMI_MODEL_BASE_URL": "base_url", "KIMI_MODEL_API_KEY": "api_key", "KIMI_MODEL_NAME": "model"},
        secret_field="api_key",
        config_dir_env="KIMI_CODE_HOME",
        npm_package="@moonshot-ai/kimi-code",
        desktop_app_id="kimi",
        managed_env=("KIMI_HOME", "KIMI_API_KEY", "KIMI_BASE_URL", "KIMI_MODEL_PROVIDER_TYPE",
                     "KIMI_MODEL_MAX_CONTEXT_SIZE", "KIMI_MODEL_CAPABILITIES", "KIMI_MODEL_DISPLAY_NAME",
                     "KIMI_MODEL_MAX_OUTPUT_SIZE", "KIMI_MODEL_REASONING_KEY", "KIMI_MODEL_THINKING_EFFORT",
                     "KIMI_MODEL_ADAPTIVE_THINKING"),
        agent_purge_harness="kimi",
        isolated_api_home=True,
        default_model="kimi-for-coding",
    ),
    ProviderSpec(
        id="qwen",
        display="Qwen Code",
        command="qwen",
        official_base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        env={"OPENAI_BASE_URL": "base_url", "OPENAI_API_KEY": "api_key", "OPENAI_MODEL": "model"},
        secret_field="api_key",
        config_dir_env="QWEN_HOME",
        npm_package="@qwen-code/qwen-code",
        desktop_app_id="qwen",
        managed_env=("DASHSCOPE_API_KEY", "BAILIAN_CODING_PLAN_API_KEY", "BAILIAN_TOKEN_PLAN_API_KEY",
                     "QWENCLOUD_API_KEY", "QWENCLOUD_TOKEN_PLAN_API_KEY"),
        agent_purge_harness="qwen",
        isolated_api_home=True,
        default_model="qwen3-coder-plus",
    ),
    ProviderSpec(
        id="glm",
        display="GLM (Claude Code)",
        command="claude",
        official_base_url="https://open.bigmodel.cn/api/anthropic",
        env={"ANTHROPIC_BASE_URL": "base_url", "ANTHROPIC_AUTH_TOKEN": "api_key", "ANTHROPIC_MODEL": "model"},
        secret_field="api_key",
        config_dir_env="CLAUDE_CONFIG_DIR",
        auth_modes=("api",),
        desktop_app_id="glm",
        managed_env=("ANTHROPIC_DEFAULT_HAIKU_MODEL", "ANTHROPIC_DEFAULT_SONNET_MODEL",
                     "ANTHROPIC_DEFAULT_OPUS_MODEL", "ANTHROPIC_DEFAULT_FABLE_MODEL", "ANTHROPIC_SMALL_FAST_MODEL",
                     "CLAUDE_CODE_SUBAGENT_MODEL"),
        agent_purge_harness="claude",
        cli_alias="claude",
        isolated_api_home=True,
        default_model="glm-5.3-flash",
    ),
)

_BY_ID = {provider.id: provider for provider in PROVIDERS}

ZCODE_CLI = ProviderSpec(
    id="zcode",
    display="ZCode CLI",
    command="zcode",
    official_base_url="",
    env={},
    secret_field="",
    auth_modes=(),
)
UPGRADE_PROVIDERS = tuple(provider for provider in PROVIDERS if provider.npm_package or provider.native_upgrade) + (
    ZCODE_CLI,
)
_UPGRADE_BY_ID = {provider.id: provider for provider in UPGRADE_PROVIDERS}


def get_provider(kind):
    try:
        return _BY_ID[kind]
    except KeyError:
        raise ValueError(f"Unknown profile type '{kind}'") from None


def provider_ids():
    return tuple(provider.id for provider in PROVIDERS)


def get_cli_provider(kind):
    provider = get_provider(kind)
    return get_provider(provider.cli_alias) if provider.cli_alias else provider


def get_upgrade_provider(kind):
    try:
        return _UPGRADE_BY_ID[kind]
    except KeyError:
        raise ValueError(f"Unknown upgrade tool '{kind}'") from None


def safety_app_id(kind):
    return get_provider(kind).desktop_app_id
