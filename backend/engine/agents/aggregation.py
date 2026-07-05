"""
MODULE NAME: aggregation.py

LAYMEN'S EVALUATION:
This module acts as the "Accountant" or "Reporter". After all the text chunks have been searched and analyzed by the AI, this file collects all that scattered data, calculates the final overall scores (plagiarism and AI generation), and writes everything down neatly into three formats: a JSON file for the website, a Markdown file for reading, and a CSV file for spreadsheets.

TECHNICAL EVALUATION:
Implements `ReportAggregationAgent`. Responsible for the reduce phase of the map-reduce-style pipeline. It mathematically computes the overall plagiarism and AI probabilities by processing a collection of disparate chunk match dictionaries. It maps findings by source URL, removes overlapping redundancies, applies threshold-based risk classifications, and manages disk I/O to output artifacts (JSON, MD, CSV) securely to the report directory.

INTERNAL CONNECTIONS:
- Inputs from: `src.agents.orchestrator.PlagiarismOrchestrator` (receives raw LLM and chunk metadata lists).
- Outputs to: Filesystem I/O in the `reports/` directory.
"""
import os
import json
import csv
import logging
from typing import Dict, List

logger = logging.getLogger(__name__)

class ReportAggregationAgent:
    """
    An agent responsible for aggregating chunk-level analyses into a unified, 
    comprehensive document-level report, and exporting it to disk in multiple formats.
    """
    def __init__(self, report_dir: str):
        """
        Initializes the ReportAggregationAgent.

        Args:
            report_dir (str): The absolute or relative path to the directory where 
                              generated reports will be saved.
        """
        self.report_dir = report_dir
        os.makedirs(report_dir, exist_ok=True)

    def aggregate_results(self, doc_id: str, original_filename: str, chunks: List[Dict], all_matches: List[Dict], chunk_ai_scores: List[int]) -> Dict:
        """
        Aggregates raw chunk data, plagiarism matches, and AI scores into a single structured report.

        This method calculates the overall document-level plagiarism score based on the highest 
        similarity found per chunk. It also computes the average AI-generation probability. It categorizes 
        the risk level, groups matches by their source URL, and then triggers the writing of JSON, 
        Markdown, and CSV files to disk.

        Args:
            doc_id (str): The unique UUID assigned to the document processing job.
            original_filename (str): The original name of the uploaded file.
            chunks (List[Dict]): The list of raw text chunks generated during ingestion.
            all_matches (List[Dict]): A list of plagiarism match dictionaries corresponding to the chunks.
            chunk_ai_scores (List[int]): A list of integer probability scores (0-100) indicating AI authorship.

        Returns:
            Dict: The fully compiled JSON-serializable report data structure.
        """
        total_chunks = len(chunks)
        if total_chunks == 0:
            return {
                "document_id": doc_id,
                "filename": original_filename,
                "overall_plagiarism_score": 0.0,
                "overall_ai_score": 0.0,
                "status": "clean",
                "total_chunks": 0,
                "plagiarized_chunks": 0,
                "matches_by_source": {},
                "detailed_matches": []
            }

        # Count unique plagiarized chunks
        plagiarized_chunk_ids = set(m["chunk_id"] for m in all_matches if m["is_plagiarized"] or m["similarity_score"] > 30)
        plagiarized_count = len(plagiarized_chunk_ids)
        
        # Calculate overall score
        # A simple and effective formula: average similarity_score of matching segments, weighted by how much of the document is affected.
        if plagiarized_count > 0:
            # Get max similarity_score per plagiarized chunk
            max_scores = {}
            for m in all_matches:
                cid = m["chunk_id"]
                score = m["similarity_score"]
                if m["is_plagiarized"] or score > 30:
                    max_scores[cid] = max(max_scores.get(cid, 0), score)
            
            sum_max_scores = sum(max_scores.values())
            overall_score = float(sum_max_scores / total_chunks)
        else:
            overall_score = 0.0
            
        # Ensure it is bounded 0-100
        overall_score = min(100.0, max(0.0, overall_score))

        # Group matches by source url
        sources = {}
        for m in all_matches:
            url = m.get("url")
            if not url:
                continue
            if url not in sources:
                sources[url] = {
                    "url": url,
                    "title": m.get("title", "Unknown Source"),
                    "match_count": 0,
                    "max_similarity": 0,
                    "matched_segments": []
                }
            
            sources[url]["match_count"] += 1
            sources[url]["max_similarity"] = max(sources[url]["max_similarity"], m.get("similarity_score", 0))
            seg = m.get("matched_segment")
            if seg and seg not in sources[url]["matched_segments"]:
                sources[url]["matched_segments"].append(seg)

        # Build detailed matches list
        detailed_matches = []
        for m in all_matches:
            detailed_matches.append({
                "chunk_id": m["chunk_id"],
                "similarity_score": m["similarity_score"],
                "matched_segment": m["matched_segment"],
                "url": m["url"],
                "title": m["title"]
            })

        status = "high risk" if overall_score > 40 else ("moderate risk" if overall_score > 15 else "clean")

        overall_ai_score = sum(chunk_ai_scores) / len(chunk_ai_scores) if chunk_ai_scores else 0.0

        report_data = {
            "document_id": doc_id,
            "filename": original_filename,
            "overall_plagiarism_score": round(overall_score, 2),
            "overall_ai_score": round(overall_ai_score, 2),
            "status": status,
            "total_chunks": total_chunks,
            "plagiarized_chunks": plagiarized_count,
            "sources": list(sources.values()),
            "detailed_matches": detailed_matches
        }

        # Write reports
        self.write_json_report(doc_id, report_data)
        self.write_markdown_report(doc_id, report_data)
        self.write_csv_report(doc_id, report_data)

        return report_data

    def write_json_report(self, doc_id: str, report_data: Dict):
        """
        Writes the aggregated report data to a JSON file.

        Args:
            doc_id (str): The UUID of the job (used for secure filename generation).
            report_data (Dict): The aggregated report payload.
        """
        # Sanitize doc_id filename to prevent path traversal
        filename = f"report_{os.path.basename(doc_id)}.json"
        path = os.path.join(self.report_dir, filename)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, indent=2)

    def write_markdown_report(self, doc_id: str, report_data: Dict):
        """
        Formats and writes the aggregated report data to a Markdown file.

        Args:
            doc_id (str): The UUID of the job.
            report_data (Dict): The aggregated report payload.
        """
        filename = f"report_{os.path.basename(doc_id)}.md"
        path = os.path.join(self.report_dir, filename)
        
        with open(path, 'w', encoding='utf-8') as f:
            f.write(f"# Plagiarism Analysis Report\n\n")
            f.write(f"**Document Name:** {report_data['filename']}\n")
            f.write(f"**Document ID:** {report_data['document_id']}\n")
            f.write(f"**Overall Plagiarism Score:** {report_data['overall_plagiarism_score']}%\n")
            f.write(f"**Status:** {report_data['status'].upper()}\n")
            f.write(f"**Total Chunks Analyzed:** {report_data['total_chunks']}\n")
            f.write(f"**Plagiarized Chunks:** {report_data['plagiarized_chunks']} ({round((report_data['plagiarized_chunks'] / report_data['total_chunks']) * 100, 1) if report_data['total_chunks'] > 0 else 0}%)\n\n")
            
            f.write(f"## Summary of Sources\n\n")
            if not report_data["sources"]:
                f.write("No matching plagiarism sources detected on the public web.\n\n")
            else:
                f.write("| Source Title | URL | Max Similarity | Match Count |\n")
                f.write("| --- | --- | --- | --- |\n")
                for s in report_data["sources"]:
                    f.write(f"| {s['title']} | [{s['url']}]({s['url']}) | {s['max_similarity']}% | {s['match_count']} |\n")
                f.write("\n")

            f.write(f"## Detailed Plagiarism Matches\n\n")
            if not report_data["detailed_matches"]:
                f.write("No matching segments found.\n")
            else:
                for idx, m in enumerate(report_data["detailed_matches"]):
                    f.write(f"### Match {idx + 1} (Chunk {m['chunk_id']})\n")
                    f.write(f"- **Similarity Score:** {m['similarity_score']}%\n")
                    f.write(f"- **Source:** [{m['title']}]({m['url']})\n")
                    f.write(f"- **Matched Text/Snippet:**\n")
                    f.write(f"  > {m['matched_segment']}\n\n")

    def write_csv_report(self, doc_id: str, report_data: Dict):
        """
        Formats and writes the aggregated report data to a comma-separated values (CSV) file.

        Args:
            doc_id (str): The UUID of the job.
            report_data (Dict): The aggregated report payload.
        """
        filename = f"report_{os.path.basename(doc_id)}.csv"
        path = os.path.join(self.report_dir, filename)
        
        with open(path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(["document_id", "filename", "overall_plagiarism_score", "status", "total_chunks", "plagiarized_chunks"])
            writer.writerow([
                report_data["document_id"],
                report_data["filename"],
                report_data["overall_plagiarism_score"],
                report_data["status"],
                report_data["total_chunks"],
                report_data["plagiarized_chunks"]
            ])
            writer.writerow([])
            writer.writerow(["source_title", "source_url", "max_similarity", "match_count"])
            for s in report_data["sources"]:
                writer.writerow([s["title"], s["url"], s["max_similarity"], s["match_count"]])
            
            writer.writerow([])
            writer.writerow(["match_index", "chunk_id", "similarity_score", "source_title", "source_url", "matched_text"])
            for idx, m in enumerate(report_data["detailed_matches"]):
                writer.writerow([idx + 1, m["chunk_id"], m["similarity_score"], m["title"], m["url"], m["matched_segment"]])
