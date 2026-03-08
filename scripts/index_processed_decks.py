import argparse
from pathlib import Path

from ai_search_common import (
    DEFAULT_PROCESSED_DIR,
    build_slide_documents,
    create_query_embedding,
    create_search_client,
    get_search_index_name,
    iter_processed_decks,
    load_dotenv_if_present,
)


def main() -> None:
    load_dotenv_if_present()

    parser = argparse.ArgumentParser(description='Upload processed PPTX deck data into Azure AI Search.')
    parser.add_argument('--processed-dir', type=Path, default=DEFAULT_PROCESSED_DIR)
    parser.add_argument('--index-name', default=get_search_index_name())
    args = parser.parse_args()

    search_client = create_search_client(args.index_name)
    uploaded_count = 0

    for path, deck in iter_processed_decks(args.processed_dir):
        documents = build_slide_documents(deck)
        for document in documents:
            document['content_vector'] = create_query_embedding(document['content'])

        results = search_client.upload_documents(documents)
        successful = sum(1 for result in results if result.succeeded)
        uploaded_count += successful
        print(f'Uploaded {successful}/{len(documents)} slide documents from {path.name}')

    print(f'Finished uploading {uploaded_count} slide documents into index {args.index_name}')


if __name__ == '__main__':
    main()