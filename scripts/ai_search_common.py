import json
import os
from pathlib import Path

from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from openai import OpenAI


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ENV_PATH = REPO_ROOT / '.env'
DEFAULT_PROCESSED_DIR = REPO_ROOT / 'data' / 'processed'
DEFAULT_INDEX_NAME = 'pptx-slides'


def load_dotenv_if_present(path: Path = DEFAULT_ENV_PATH) -> None:
    if not path.exists():
        return

    for raw_line in path.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def get_required_env(name: str) -> str:
    value = os.environ.get(name, '').strip()
    if not value:
        raise ValueError(f'Missing required environment variable: {name}')
    return value


def get_search_index_name() -> str:
    return os.environ.get('AZURE_SEARCH_INDEX_NAME', DEFAULT_INDEX_NAME).strip() or DEFAULT_INDEX_NAME


def create_index_client() -> SearchIndexClient:
    return SearchIndexClient(
        endpoint=get_required_env('AZURE_SEARCH_SERVICE_ENDPOINT'),
        credential=AzureKeyCredential(get_required_env('AZURE_SEARCH_ADMIN_KEY')),
    )


def create_search_client(index_name: str | None = None) -> SearchClient:
    return SearchClient(
        endpoint=get_required_env('AZURE_SEARCH_SERVICE_ENDPOINT'),
        index_name=index_name or get_search_index_name(),
        credential=AzureKeyCredential(get_required_env('AZURE_SEARCH_ADMIN_KEY')),
    )


def create_openai_client() -> OpenAI:
    endpoint = get_required_env('AZURE_AI_FOUNDRY_RESOURCE_ENDPOINT').rstrip('/')
    if not endpoint.endswith('/openai/v1'):
        endpoint = f'{endpoint}/openai/v1'
    api_key = os.environ.get('AZURE_OPENAI_API_KEY', '').strip()
    if not api_key:
        api_key = get_bearer_token_provider(
            DefaultAzureCredential(),
            'https://cognitiveservices.azure.com/.default',
        )
    return OpenAI(
        base_url=f'{endpoint}/',
        api_key=api_key,
    )


def create_query_embedding(text: str) -> list[float]:
    client = create_openai_client()
    response = client.embeddings.create(
        model=get_required_env('AZURE_OPENAI_EMBEDDING_DEPLOYMENT'),
        input=text,
    )
    return response.data[0].embedding


def infer_embedding_dimensions() -> int:
    return len(create_query_embedding('pptx rag index warmup'))


def iter_processed_decks(processed_dir: Path | None = None):
    root = processed_dir or DEFAULT_PROCESSED_DIR
    for path in sorted(root.glob('*.json')):
        yield path, json.loads(path.read_text(encoding='utf-8'))


def build_slide_documents(deck: dict) -> list[dict]:
    technologies = [value for value in deck.get('technologies', []) if value]
    milestone_names = [item.get('name') for item in deck.get('milestones', []) if item.get('name')]
    milestone_details = [
        ' — '.join(part for part in [
            item.get('name', ''),
            item.get('date', ''),
            item.get('status', ''),
            item.get('description', ''),
        ] if part)
        for item in deck.get('milestones', [])
        if item.get('name')
    ]
    risk_descriptions = [item.get('description') for item in deck.get('risks', []) if item.get('description')]
    risk_details = [
        ' — '.join(part for part in [
            item.get('description', ''),
            f"Severity: {item['severity']}" if item.get('severity') else '',
            f"Mitigation: {item['mitigation']}" if item.get('mitigation') else '',
            f"Owner: {item['owner']}" if item.get('owner') else '',
        ] if part)
        for item in deck.get('risks', [])
        if item.get('description')
    ]
    project_summary = deck.get('project_summary') or ''
    source_path = deck.get('source_path') or ''
    file_name = deck.get('file_name') or ''
    slide_summaries = deck.get('slide_summaries', []) or []

    if not slide_summaries:
        slide_summaries = [
            {
                'slide_number': 0,
                'title': deck.get('project_name') or file_name,
                'summary': project_summary,
                'visual_analysis': None,
                'notes': None,
                'assets': [],
            }
        ]

    documents: list[dict] = []
    for slide in slide_summaries:
        slide_number = slide.get('slide_number', 0)
        visual_analysis = slide.get('visual_analysis') or ''
        notes = slide.get('notes') or ''
        assets = slide.get('assets', []) or []
        rendered_asset_path = assets[0].get('relative_path') if assets else ''
        content = '\n\n'.join(
            part
            for part in [
                project_summary,
                slide.get('summary') or '',
                visual_analysis,
                notes,
                f"Technologies: {', '.join(technologies)}" if technologies else '',
                f"Milestones: {'; '.join(milestone_details)}" if milestone_details else '',
                f"Risks: {'; '.join(risk_details)}" if risk_details else '',
            ]
            if part
        ).strip()

        documents.append(
            {
                'id': f"{deck['id']}-slide-{slide_number}",
                'deck_id': deck['id'],
                'file_name': file_name,
                'source_path': source_path,
                'project_name': deck.get('project_name') or '',
                'project_status': deck.get('project_status') or 'unknown',
                'current_phase': deck.get('current_phase') or '',
                'project_summary': project_summary,
                'technologies': technologies,
                'milestone_names': milestone_names,
                'risk_descriptions': risk_descriptions,
                'slide_number': slide_number,
                'title': slide.get('title') or deck.get('project_name') or file_name,
                'content': content,
                'notes': notes,
                'visual_analysis': visual_analysis,
                'rendered_asset_path': rendered_asset_path or '',
                'citation': f'{file_name}#slide-{slide_number}',
            }
        )

    return documents