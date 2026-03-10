import json
import logging
from typing import Any

from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery
from openai import OpenAI

from models import ProcessedDeck, SearchHit, SearchResponse


logger = logging.getLogger(__name__)


class AiSearchClient:
    def __init__(
        self,
        search_endpoint: str,
        search_admin_key: str,
        index_name: str,
        openai_endpoint: str,
        openai_api_key: str,
        embedding_deployment: str,
        chat_deployment: str = "",
    ):
        self.search_endpoint = search_endpoint.rstrip("/")
        self.search_admin_key = search_admin_key
        self.index_name = index_name
        self.openai_endpoint = openai_endpoint.rstrip("/")
        self.openai_api_key = openai_api_key
        self.embedding_deployment = embedding_deployment
        self.chat_deployment = chat_deployment
        self._search_client: SearchClient | None = None
        self._openai_client: OpenAI | None = None
        self._token_provider = None

    def index_deck(self, deck: ProcessedDeck) -> tuple[int, list[dict[str, Any]]]:
        documents = self._build_slide_documents(deck)
        for document in documents:
            document["content_vector"] = self._embed_text(document["content"])

        logger.info("Uploading deck to Azure AI Search deck_id=%s document_count=%s", deck.id, len(documents))
        results = self._get_search_client().upload_documents(documents)
        succeeded = sum(1 for result in results if result.succeeded)
        logger.info("Azure AI Search upload complete deck_id=%s succeeded=%s total=%s", deck.id, succeeded, len(documents))

        # Return documents without the vector field for debug display
        docs_without_vectors = [
            {k: v for k, v in doc.items() if k != "content_vector"}
            for doc in documents
        ]
        return succeeded, docs_without_vectors

    def search_projects(self, query: str, top: int = 8) -> SearchResponse:
        query = query.strip()
        search_kwargs: dict[str, Any] = {
            "top": top,
            "include_total_count": True,
            "select": [
                "id",
                "deck_id",
                "file_name",
                "source_path",
                "project_name",
                "project_status",
                "current_phase",
                "project_summary",
                "technologies",
                "milestone_names",
                "risk_descriptions",
                "slide_number",
                "title",
                "content",
                "notes",
                "visual_analysis",
                "rendered_asset_path",
                "citation",
            ],
        }

        search_text: str | None = query or "*"
        if query:
            search_kwargs["vector_queries"] = [
                VectorizedQuery(
                    vector=self._embed_text(query),
                    fields="content_vector",
                    k_nearest_neighbors=top,
                )
            ]
            search_kwargs["query_type"] = "semantic"
            search_kwargs["semantic_configuration_name"] = "pptx-semantic-config"
            search_kwargs["query_caption"] = "extractive"

        logger.info("Running Azure AI Search query=%r top=%s", query, top)
        results = self._get_search_client().search(search_text=search_text, **search_kwargs)
        items: list[SearchHit] = []

        for result in results:
            captions = result.get("@search.captions") or []
            caption_text = None
            if captions:
                caption = captions[0]
                caption_text = getattr(caption, "highlights", None) or getattr(caption, "text", None)

            raw_document = {
                "id": result.get("id"),
                "deck_id": result.get("deck_id"),
                "file_name": result.get("file_name"),
                "source_path": result.get("source_path"),
                "project_name": result.get("project_name"),
                "project_status": result.get("project_status"),
                "current_phase": result.get("current_phase"),
                "project_summary": result.get("project_summary"),
                "technologies": result.get("technologies") or [],
                "milestone_names": result.get("milestone_names") or [],
                "risk_descriptions": result.get("risk_descriptions") or [],
                "slide_number": result.get("slide_number"),
                "title": result.get("title"),
                "content": result.get("content"),
                "notes": result.get("notes"),
                "visual_analysis": result.get("visual_analysis"),
                "rendered_asset_path": result.get("rendered_asset_path"),
                "citation": result.get("citation"),
                "@search.score": result.get("@search.score"),
                "@search.reranker_score": result.get("@search.reranker_score"),
                "@search.captions": [
                    {
                        "text": getattr(caption, "text", None),
                        "highlights": getattr(caption, "highlights", None),
                    }
                    for caption in captions
                ],
            }

            items.append(
                SearchHit(
                    id=result["id"],
                    deck_id=result.get("deck_id") or "",
                    file_name=result.get("file_name") or "",
                    source_path=result.get("source_path"),
                    project_name=result.get("project_name") or "",
                    project_status=result.get("project_status") or "unknown",
                    current_phase=result.get("current_phase"),
                    project_summary=result.get("project_summary"),
                    technologies=result.get("technologies") or [],
                    milestone_names=result.get("milestone_names") or [],
                    risk_descriptions=result.get("risk_descriptions") or [],
                    slide_number=result.get("slide_number"),
                    title=result.get("title") or "Untitled result",
                    content=result.get("content") or "",
                    notes=result.get("notes"),
                    visual_analysis=result.get("visual_analysis"),
                    rendered_asset_path=result.get("rendered_asset_path"),
                    citation=result.get("citation") or result["id"],
                    search_score=result.get("@search.score"),
                    reranker_score=result.get("@search.reranker_score"),
                    caption=caption_text,
                    provider="azure-ai-search",
                    raw_document=json.loads(json.dumps(raw_document)),
                )
            )

        answer = self._generate_answer(query, items) if query and items else None
        return SearchResponse(total=results.get_count() or len(items), provider="azure-ai-search", answer=answer, items=items)

    def _generate_answer(self, query: str, items: list[SearchHit]) -> str | None:
        if not self.chat_deployment:
            logger.warning("No chat deployment configured; skipping answer generation")
            return None

        context_parts: list[str] = []
        for item in items:
            part = f"[{item.citation}] {item.title}\n{item.content}"
            if item.visual_analysis:
                part += f"\nVisual analysis: {item.visual_analysis}"
            context_parts.append(part)
        context_block = "\n\n---\n\n".join(context_parts)

        system_prompt = (
            "You are a helpful project-status assistant. Answer the user's question "
            "using ONLY the search results provided below. Cite slides using their "
            "[citation] labels. If the results do not contain enough information, say so. "
            "Be concise and direct."
        )

        try:
            response = self._get_openai_client().chat.completions.create(
                model=self.chat_deployment,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Search results:\n\n{context_block}\n\nQuestion: {query}"},
                ],
                temperature=0.2,
                max_completion_tokens=1024,
            )
            return response.choices[0].message.content
        except Exception:
            logger.exception("LLM answer generation failed for query=%r", query)
            return None

    def _get_search_client(self) -> SearchClient:
        if self._search_client is None:
            self._search_client = SearchClient(
                endpoint=self.search_endpoint,
                index_name=self.index_name,
                credential=AzureKeyCredential(self.search_admin_key),
            )
        return self._search_client

    def _get_openai_client(self) -> OpenAI:
        if self._openai_client is None:
            endpoint = self.openai_endpoint
            if not endpoint.endswith("/openai/v1"):
                endpoint = f"{endpoint}/openai/v1"
            api_key = self.openai_api_key
            auth_mode = "api-key"
            if not api_key:
                if self._token_provider is None:
                    self._token_provider = get_bearer_token_provider(
                        DefaultAzureCredential(),
                        "https://cognitiveservices.azure.com/.default",
                    )
                api_key = self._token_provider
                auth_mode = "entra-id"

            logger.info("Creating backend Azure OpenAI client endpoint=%s auth_mode=%s", endpoint, auth_mode)
            self._openai_client = OpenAI(base_url=f"{endpoint}/", api_key=api_key)
        return self._openai_client

    def _embed_text(self, text: str) -> list[float]:
        response = self._get_openai_client().embeddings.create(
            model=self.embedding_deployment,
            input=text,
        )
        return response.data[0].embedding

    def _build_slide_documents(self, deck: ProcessedDeck) -> list[dict[str, Any]]:
        milestone_names = [item.name for item in deck.milestones if item.name]
        risk_descriptions = [item.description for item in deck.risks if item.description]
        documents: list[dict[str, Any]] = []

        for slide in deck.slide_summaries:
            rendered_asset_path = slide.assets[0].relative_path if slide.assets else ""
            content_parts = [
                deck.project_summary,
                slide.summary,
                slide.visual_analysis or "",
                slide.notes or "",
                f"Technologies: {', '.join(deck.technologies)}" if deck.technologies else "",
                f"Milestones: {'; '.join(milestone_names)}" if milestone_names else "",
                f"Risks: {'; '.join(risk_descriptions)}" if risk_descriptions else "",
            ]
            content = "\n\n".join(part for part in content_parts if part).strip()
            documents.append(
                {
                    "id": f"{deck.id}-slide-{slide.slide_number}",
                    "deck_id": deck.id,
                    "file_name": deck.file_name,
                    "source_path": deck.source_path,
                    "project_name": deck.project_name,
                    "project_status": deck.project_status,
                    "current_phase": deck.current_phase or "",
                    "project_summary": deck.project_summary,
                    "technologies": deck.technologies,
                    "milestone_names": milestone_names,
                    "risk_descriptions": risk_descriptions,
                    "slide_number": slide.slide_number,
                    "title": slide.title,
                    "content": content,
                    "notes": slide.notes or "",
                    "visual_analysis": slide.visual_analysis or "",
                    "rendered_asset_path": rendered_asset_path,
                    "citation": f"{deck.file_name}#slide-{slide.slide_number}",
                }
            )

        if not documents:
            documents.append(
                {
                    "id": f"{deck.id}-slide-0",
                    "deck_id": deck.id,
                    "file_name": deck.file_name,
                    "source_path": deck.source_path,
                    "project_name": deck.project_name,
                    "project_status": deck.project_status,
                    "current_phase": deck.current_phase or "",
                    "project_summary": deck.project_summary,
                    "technologies": deck.technologies,
                    "milestone_names": milestone_names,
                    "risk_descriptions": risk_descriptions,
                    "slide_number": 0,
                    "title": deck.project_name,
                    "content": deck.project_summary,
                    "notes": "",
                    "visual_analysis": "",
                    "rendered_asset_path": "",
                    "citation": f"{deck.file_name}#slide-0",
                }
            )

        return documents


def local_search_to_hit(deck: ProcessedDeck) -> SearchHit:
    return SearchHit(
        id=deck.id,
        deck_id=deck.id,
        file_name=deck.file_name,
        source_path=deck.source_path,
        project_name=deck.project_name,
        project_status=deck.project_status,
        current_phase=deck.current_phase,
        project_summary=deck.project_summary,
        technologies=deck.technologies,
        milestone_names=[milestone.name for milestone in deck.milestones if milestone.name],
        risk_descriptions=[risk.description for risk in deck.risks if risk.description],
        slide_number=None,
        title=deck.project_name,
        citation=deck.file_name,
        content=deck.project_summary,
        rendered_asset_path=deck.slide_summaries[0].assets[0].relative_path if deck.slide_summaries and deck.slide_summaries[0].assets else None,
        provider="local-file-store",
        raw_document=deck.model_dump(mode="json"),
    )
