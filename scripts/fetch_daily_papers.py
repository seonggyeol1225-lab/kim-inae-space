#!/usr/bin/env python3
"""
김인애의 공간 — 매일 자동 해외 미생물학·폐결핵·스트레스 과립 논문 수집 스크립트
- 외부 패키지 설치 불필요 (Python 3 표준 라이브러리만 사용)
- 기존 archive_data.json 데이터를 절대 삭제하지 않고 신규 논문만 영구 누적
"""
import datetime
import json
import os
import re
import urllib.parse
import urllib.request

ARCHIVE_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "archive_data.json")

QUERY = (
    '(microbiology OR "Mycobacterium tuberculosis" OR "stress granules" '
    'OR microbiome OR bacteriophage OR "antimicrobial resistance")'
)
API_URL = (
    "https://www.ebi.ac.uk/europepmc/webservices/rest/search?query="
    + urllib.parse.quote(QUERY)
    + "&resultType=lite&sort_date:y&format=json&pageSize=20"
)

GLOSSARY = [
    ("tuberculosis", "폐결핵"),
    ("mycobacterium", "결핵균/마이코박테리아"),
    ("stress granule", "스트레스 과립"),
    ("g3bp1", "G3BP1 스트레스 과립"),
    ("microbiome", "마이크로바이옴"),
    ("bacteriophage", "박테리오파지"),
    ("antimicrobial resistance", "항생제 내성"),
    ("antibiotic resistance", "항생제 내성"),
    ("metagenomic", "메타게노믹스"),
    ("biofilm", "바이오필름"),
]


def tag_and_summarize(title_en: str, journal: str):
    lower = title_en.lower()
    terms = []
    tags = []
    for en, ko in GLOSSARY:
        if en in lower and ko not in terms:
            terms.append(ko)
    if any(k in lower for k in ("tuberculosis", "mycobacteri", "mtb")):
        tags.append("폐결핵")
    if any(k in lower for k in ("stress granule", "g3bp1", "ddx3x")):
        tags.append("스트레스 과립")
    if any(k in lower for k in ("microbiom", "microbiota", "gut")):
        tags.append("마이크로바이옴")
    if any(k in lower for k in ("resist", "antibiotic", "antimicrobial")):
        tags.append("항생제 내성")
    if "phage" in lower:
        tags.append("박테리오파지")
    if not tags:
        tags.append("임상·진단")

    kw = "·".join(terms[:4]) if terms else "미생물학"
    title_ko = f"[매일 자동 수집 · {kw}] {title_en}"
    summary_ko = (
        f"{journal}에 최근 등재된 {kw} 분야의 최신 영문 연구 논문입니다. "
        "'전문 한국어 번역 보기' 버튼으로 원문 전체를 한국어로 바로 읽을 수 있습니다."
    )
    return title_ko, summary_ko, tags


def main():
    if os.path.exists(ARCHIVE_PATH):
        with open(ARCHIVE_PATH, "r", encoding="utf-8") as f:
            archive = json.load(f)
    else:
        archive = {"updatedAt": "", "articles": []}

    existing = archive.get("articles", [])
    seen_ids = {a.get("id") for a in existing if a.get("id")}
    seen_dois = {(a.get("doi") or "").lower() for a in existing if a.get("doi")}
    seen_titles = {(a.get("titleEn") or "").strip().lower() for a in existing if a.get("titleEn")}

    req = urllib.request.Request(API_URL, headers={"User-Agent": "KimInAeSpaceBot/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    results = data.get("resultList", {}).get("result", [])
    added = []
    for p in results:
        pid = "epmc-" + str(p.get("id") or p.get("pmid") or "")
        title_en = re.sub(r"<[^>]+>", "", p.get("title") or "").strip().rstrip(".")
        doi = (p.get("doi") or "").strip()
        if not title_en or pid in seen_ids or (doi and doi.lower() in seen_dois) or title_en.lower() in seen_titles:
            continue

        journal = p.get("journalTitle") or "Europe PMC Indexed Journal"
        pub_date = p.get("firstPublicationDate") or datetime.date.today().isoformat()
        url = f"https://doi.org/{doi}" if doi else f"https://europepmc.org/article/{p.get('source', 'MED')}/{p.get('id', '')}"
        title_ko, summary_ko, tags = tag_and_summarize(title_en, journal)

        added.append({
            "id": pid,
            "category": "paper",
            "source": journal,
            "date": pub_date,
            "titleKo": title_ko,
            "titleEn": title_en,
            "authors": p.get("authorString") or "Author list in original paper",
            "doi": doi,
            "url": url,
            "summaryKo": summary_ko,
            "summaryEn": f"Auto-archived via Europe PMC ({journal}, {pub_date}). {title_en}.",
            "highlights": [
                "GitHub Actions 매일 자동 수집으로 영구 아카이브에 추가된 최신 해외 논문",
                "이전 모든 논문·메모·북마크를 유지한 채 누적 보존"
            ],
            "tags": tags,
        })
        seen_ids.add(pid)
        if doi:
            seen_dois.add(doi.lower())
        seen_titles.add(title_en.lower())

    archive["updatedAt"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    archive["articles"] = added + existing

    with open(ARCHIVE_PATH, "w", encoding="utf-8") as f:
        json.dump(archive, f, ensure_ascii=False, indent=2)

    print(f"Added {len(added)} new papers. Total archived: {len(archive['articles'])}")


if __name__ == "__main__":
    main()
