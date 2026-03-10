import base64
import json
import logging
import time
from pathlib import Path

from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI
from pydantic import BaseModel, Field

from models import Milestone, RiskItem


logger = logging.getLogger(__name__)
PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
SYSTEM_PROMPT_PATH = PROMPTS_DIR / "slide_analysis_system.md"
USER_PROMPT_PATH = PROMPTS_DIR / "slide_analysis_user.md"


class VisualInsight(BaseModel):
    summary: str
    technologies: list[str] = Field(default_factory=list)
    milestones: list[Milestone] = Field(default_factory=list)
    risks: list[RiskItem] = Field(default_factory=list)


class VisualLLMConfigurationError(ValueError):
    pass


class VisualLLMEnricher:
    def __init__(
        self,
        endpoint: str,
        deployment: str,
        api_key: str,
    ):
        self.endpoint = endpoint.rstrip("/")
        self.deployment = deployment
        self.api_key = api_key
        self._client: OpenAI | None = None
        self._token_provider = None
        self._system_prompt = self._load_prompt(SYSTEM_PROMPT_PATH)
        self._user_prompt_template = self._load_prompt(USER_PROMPT_PATH)
        self._validate_configuration()

    def _validate_configuration(self) -> None:
        missing: list[str] = []
        if not self.endpoint:
            missing.append("AZURE_AI_FOUNDRY_RESOURCE_ENDPOINT")
        if not self.deployment:
            missing.append("AZURE_OPENAI_CHAT_DEPLOYMENT")
        if missing:
            raise VisualLLMConfigurationError(
                "Visual-heavy slide processing requires an Azure OpenAI vision-capable deployment. "
                f"Missing required settings: {', '.join(missing)}"
            )

        if "/api/projects/" in self.endpoint:
            raise VisualLLMConfigurationError(
                "AZURE_AI_FOUNDRY_RESOURCE_ENDPOINT must be an Azure OpenAI inference endpoint, not an AI Foundry project URL. "
                "Use a base URL such as https://<resource-name>.openai.azure.com"
            )

    def analyze_slide(
        self,
        image_path: Path,
        slide_number: int,
        slide_title: str,
        extracted_text: str,
        notes: str,
        charts: list[dict],
        tables: list[list[list[str]]],
    ) -> VisualInsight:
        if not image_path.exists():
            raise FileNotFoundError(f"Rendered slide image not found: {image_path}")

        client = self._get_client()
        image_data = base64.b64encode(image_path.read_bytes()).decode("utf-8")
        prompt = self._build_prompt(slide_title, extracted_text, notes, charts, tables)
        prompt_preview = " ".join(prompt.split())[:400]
        start_time = time.perf_counter()

        logger.info(
            "Starting LLM slide analysis slide_number=%s title=%r deployment=%s image_path=%s prompt_chars=%s",
            slide_number,
            slide_title,
            self.deployment,
            image_path,
            len(prompt),
        )
        logger.debug(
            "LLM prompt preview slide_number=%s title=%r preview=%r",
            slide_number,
            slide_title,
            prompt_preview,
        )

        try:
            response = client.chat.completions.create(
                model=self.deployment,
                response_format={"type": "json_object"},
                max_completion_tokens=700,
                messages=[
                    {
                        "role": "system",
                        "content": self._system_prompt,
                    },
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/png;base64,{image_data}"},
                            },
                        ],
                    },
                ],
            )
        except Exception:
            logger.exception(
                "LLM slide analysis failed slide_number=%s title=%r deployment=%s",
                slide_number,
                slide_title,
                self.deployment,
            )
            raise

        elapsed_ms = int((time.perf_counter() - start_time) * 1000)
        usage = getattr(response, "usage", None)
        logger.info(
            "Completed LLM slide analysis slide_number=%s title=%r deployment=%s latency_ms=%s prompt_tokens=%s completion_tokens=%s total_tokens=%s",
            slide_number,
            slide_title,
            self.deployment,
            elapsed_ms,
            getattr(usage, "prompt_tokens", "n/a"),
            getattr(usage, "completion_tokens", "n/a"),
            getattr(usage, "total_tokens", "n/a"),
        )

        content = response.choices[0].message.content or ""
        return VisualInsight.model_validate(json.loads(content))

    def _get_client(self) -> OpenAI:
        if self._client is not None:
            return self._client

        base_url = self.endpoint
        if not base_url.endswith("/openai/v1"):
            base_url = f"{base_url}/openai/v1"

        api_key = self.api_key
        auth_mode = "api-key"
        if not api_key:
            if self._token_provider is None:
                self._token_provider = get_bearer_token_provider(
                    DefaultAzureCredential(),
                    "https://cognitiveservices.azure.com/.default",
                )
            api_key = self._token_provider
            auth_mode = "entra-id"

        logger.info("Creating Azure OpenAI client base_url=%s deployment=%s auth_mode=%s", base_url, self.deployment, auth_mode)
        self._client = OpenAI(
            base_url=f"{base_url}/",
            api_key=api_key,
        )
        return self._client

    def _load_prompt(self, path: Path) -> str:
        if not path.exists():
            raise FileNotFoundError(f"Prompt file not found: {path}")
        prompt = path.read_text(encoding="utf-8").strip()
        logger.info("Loaded prompt template path=%s chars=%s", path, len(prompt))
        return prompt

    def _build_prompt(
        self,
        slide_title: str,
        extracted_text: str,
        notes: str,
        charts: list[dict],
        tables: list[list[list[str]]],
    ) -> str:
        return self._user_prompt_template.format(
            slide_title=slide_title,
            extracted_text=extracted_text[:4000] or "None",
            notes=notes[:2000] or "None",
            charts_json=json.dumps(charts[:2]),
            tables_json=json.dumps(tables[:2]),
        )