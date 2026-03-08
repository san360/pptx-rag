import argparse

from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration,
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    SearchableField,
    SemanticConfiguration,
    SemanticField,
    SemanticPrioritizedFields,
    SemanticSearch,
    SimpleField,
    VectorSearch,
    VectorSearchProfile,
)

from ai_search_common import create_index_client, get_search_index_name, infer_embedding_dimensions, load_dotenv_if_present


def build_index(index_name: str, embedding_dimensions: int) -> SearchIndex:
    fields = [
        SimpleField(name='id', type=SearchFieldDataType.String, key=True, filterable=True, sortable=True),
        SimpleField(name='deck_id', type=SearchFieldDataType.String, filterable=True, sortable=True),
        SearchableField(name='file_name', type=SearchFieldDataType.String, filterable=True, sortable=True),
        SearchableField(name='source_path', type=SearchFieldDataType.String, filterable=True),
        SearchableField(name='project_name', type=SearchFieldDataType.String, filterable=True, sortable=True),
        SimpleField(name='project_status', type=SearchFieldDataType.String, filterable=True, facetable=True, sortable=True),
        SearchableField(name='current_phase', type=SearchFieldDataType.String, filterable=True),
        SearchableField(name='project_summary', type=SearchFieldDataType.String),
        SearchField(
            name='technologies',
            type=SearchFieldDataType.Collection(SearchFieldDataType.String),
            searchable=True,
            filterable=True,
            facetable=True,
        ),
        SearchField(
            name='milestone_names',
            type=SearchFieldDataType.Collection(SearchFieldDataType.String),
            searchable=True,
        ),
        SearchField(
            name='risk_descriptions',
            type=SearchFieldDataType.Collection(SearchFieldDataType.String),
            searchable=True,
        ),
        SimpleField(name='slide_number', type=SearchFieldDataType.Int32, filterable=True, sortable=True),
        SearchableField(name='title', type=SearchFieldDataType.String),
        SearchableField(name='content', type=SearchFieldDataType.String),
        SearchableField(name='notes', type=SearchFieldDataType.String),
        SearchableField(name='visual_analysis', type=SearchFieldDataType.String),
        SearchableField(name='rendered_asset_path', type=SearchFieldDataType.String, filterable=True),
        SearchableField(name='citation', type=SearchFieldDataType.String, filterable=True, sortable=True),
        SearchField(
            name='content_vector',
            type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
            searchable=True,
            vector_search_dimensions=embedding_dimensions,
            vector_search_profile_name='pptx-hnsw-profile',
        ),
    ]

    vector_search = VectorSearch(
        algorithms=[HnswAlgorithmConfiguration(name='pptx-hnsw')],
        profiles=[
            VectorSearchProfile(
                name='pptx-hnsw-profile',
                algorithm_configuration_name='pptx-hnsw',
            )
        ],
    )

    semantic_search = SemanticSearch(
        configurations=[
            SemanticConfiguration(
                name='pptx-semantic-config',
                prioritized_fields=SemanticPrioritizedFields(
                    title_field=SemanticField(field_name='title'),
                    keywords_fields=[SemanticField(field_name='technologies')],
                    content_fields=[
                        SemanticField(field_name='content'),
                        SemanticField(field_name='project_summary'),
                        SemanticField(field_name='notes'),
                        SemanticField(field_name='visual_analysis'),
                    ],
                ),
            )
        ],
        default_configuration_name='pptx-semantic-config',
    )

    return SearchIndex(
        name=index_name,
        fields=fields,
        vector_search=vector_search,
        semantic_search=semantic_search,
    )


def main() -> None:
    load_dotenv_if_present()

    parser = argparse.ArgumentParser(description='Create or update the Azure AI Search index for PPTX slide search.')
    parser.add_argument('--index-name', default=get_search_index_name())
    args = parser.parse_args()

    embedding_dimensions = infer_embedding_dimensions()
    index = build_index(args.index_name, embedding_dimensions)
    result = create_index_client().create_or_update_index(index)
    print(f'Created or updated Azure AI Search index: {result.name} (embedding dimensions: {embedding_dimensions})')


if __name__ == '__main__':
    main()