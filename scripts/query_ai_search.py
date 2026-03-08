import argparse

from azure.search.documents.models import VectorizedQuery

from ai_search_common import create_query_embedding, create_search_client, get_search_index_name, load_dotenv_if_present


def main() -> None:
    load_dotenv_if_present()

    parser = argparse.ArgumentParser(description='Run keyword, semantic, vector, or hybrid queries against the PPTX Azure AI Search index.')
    parser.add_argument('query', help='Search text to run against Azure AI Search')
    parser.add_argument('--index-name', default=get_search_index_name())
    parser.add_argument('--mode', choices=['keyword', 'semantic', 'vector', 'hybrid'], default='hybrid')
    parser.add_argument('--top', type=int, default=5)
    args = parser.parse_args()

    client = create_search_client(args.index_name)
    search_text = args.query
    search_kwargs = {
        'select': [
            'project_name',
            'project_status',
            'title',
            'slide_number',
            'citation',
            'rendered_asset_path',
            'content',
        ],
        'top': args.top,
        'include_total_count': True,
    }

    if args.mode in {'vector', 'hybrid'}:
        search_kwargs['vector_queries'] = [
            VectorizedQuery(
                vector=create_query_embedding(args.query),
                fields='content_vector',
                k_nearest_neighbors=args.top,
            )
        ]

    if args.mode in {'semantic', 'hybrid'}:
        search_kwargs['query_type'] = 'semantic'
        search_kwargs['semantic_configuration_name'] = 'pptx-semantic-config'
        search_kwargs['query_caption'] = 'extractive'

    if args.mode == 'vector':
        search_text = None

    results = client.search(search_text=search_text, **search_kwargs)
    print(f'Total matches: {results.get_count()}')

    for result in results:
        print('-' * 80)
        print(f"Project: {result.get('project_name')} [{result.get('project_status')}]")
        print(f"Slide: {result.get('slide_number')} | Title: {result.get('title')}")
        print(f"Citation: {result.get('citation')}")
        if result.get('rendered_asset_path'):
            print(f"Rendered asset: {result.get('rendered_asset_path')}")
        captions = result.get('@search.captions') or []
        if captions:
            print(f"Caption: {captions[0].highlights or captions[0].text}")
        print(f"Content preview: {(result.get('content') or '')[:300]}")


if __name__ == '__main__':
    main()