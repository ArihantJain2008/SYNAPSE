import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from services.gmail_reader import search_messages


SEARCH_QUERIES = [
    'has:attachment {filename:jpg filename:jpeg filename:png filename:webp} '
    '{notice announcement circular}',

    'has:attachment {filename:jpg filename:jpeg filename:png filename:webp} '
    '{college university academic}',

    'has:attachment {filename:jpg filename:jpeg filename:png filename:webp} '
    '{event exam deadline registration}',
]

RESULTS_PER_QUERY = 10


def main():
    print("=" * 70)
    print("ACADEMIC AI - GMAIL IMAGE CANDIDATE FINDER")
    print("=" * 70)
    print("Mode: METADATA ONLY")
    print("Email bodies: NOT retrieved")
    print("Attachments: NOT downloaded")
    print("Vision: NOT run")
    print("Gmail modifications: NONE")
    print()

    candidates = {}
    query_counts = []

    for query_index, query in enumerate(SEARCH_QUERIES, start=1):
        print(f"Running search {query_index}/{len(SEARCH_QUERIES)}...")

        messages = search_messages(
            query=query,
            max_results=RESULTS_PER_QUERY,
        )

        query_counts.append(len(messages))

        for message in messages:
            # IDs are used internally only for deduplication.
            message_id = message.get("id")

            if message_id and message_id not in candidates:
                candidates[message_id] = {
                    "subject": message.get("subject", ""),
                    "sender": message.get("sender", ""),
                    "date": message.get("date", ""),
                    "matched_query": query_index,
                }

    print("\n" + "=" * 70)
    print("CANDIDATE RESULTS")
    print("=" * 70)

    print(f"Searches completed: {len(SEARCH_QUERIES)}")
    print(f"Results per search: {RESULTS_PER_QUERY}")
    print(f"Raw results by search: {query_counts}")
    print(f"Unique candidates: {len(candidates)}")
    print()

    for index, candidate in enumerate(candidates.values(), start=1):
        print("-" * 70)
        print(f"Candidate #{index}")
        print(f"  Subject: {candidate['subject']}")
        print(f"  Sender:  {candidate['sender']}")
        print(f"  Date:    {candidate['date']}")
        print(f"  Search:  {candidate['matched_query']}")

    print("\n" + "=" * 70)
    print("SAFETY SUMMARY")
    print("=" * 70)
    print("Email bodies retrieved: NO")
    print("Attachments downloaded: NO")
    print("Vision inference:      NO")
    print("Gmail modified:        NO")
    print("IDs printed:           NO")
    print("IDs saved:             NO")
    print("=" * 70)


if __name__ == "__main__":
    main()
    