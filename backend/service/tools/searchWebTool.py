from langchain.tools import tool


class SearchWebTool:
    def build(self):
        @tool
        def search_web(query: str) -> str:
            """웹에서 정보를 검색해 요약 결과를 반환한다."""
            return "검색 결과..."

        return search_web