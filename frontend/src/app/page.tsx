"use client";

import { useState, useEffect } from "react";
import { Upload, FileText, CheckCircle, AlertCircle, Loader2, Trash2 } from "lucide-react";

export default function Home() {
  const [rfpFiles, setRfpFiles] = useState<FileList | null>(null);
  const [prebidFiles, setPrebidFiles] = useState<FileList | null>(null);
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState<{ type: "success" | "error"; message: string } | null>(null);
  const [documents, setDocuments] = useState<any[]>([]);
  const [activeTab, setActiveTab] = useState<"ingest" | "analyze">("ingest");
  const [analysisFile, setAnalysisFile] = useState<FileList | null>(null);
  const [analysisResults, setAnalysisResults] = useState<any | null>(null);

  // Fetch documents on load
  useEffect(() => {
    fetchDocuments();
  }, []);

  async function fetchDocuments() {
    try {
      const res = await fetch("http://localhost:8000/documents");
      if (res.ok) {
        const data = await res.json();
        setDocuments(data.documents);
      }
    } catch (e) {
      console.error("Failed to fetch documents");
    }
  }

  const handleDelete = async (filename: string) => {
    if (!confirm(`Are you sure you want to delete ${filename}? This will remove it from the knowledge base.`)) {
      return;
    }

    setLoading(true);
    try {
      const response = await fetch(`http://localhost:8000/documents/${encodeURIComponent(filename)}`, {
        method: "DELETE",
      });

      if (response.ok) {
        setStatus({ type: "success", message: `Document ${filename} deleted successfully` });
        fetchDocuments();
      } else {
        const errorData = await response.json();
        setStatus({ type: "error", message: errorData.detail || "Failed to delete document" });
      }
    } catch (err) {
      setStatus({ type: "error", message: "Failed to connect to the server" });
    } finally {
      setLoading(false);
      setTimeout(() => setStatus(null), 5000);
    }
  };

  const handleUpload = async (type: "rfp" | "prebid") => {
    const files = type === "rfp" ? rfpFiles : prebidFiles;
    if (!files || files.length === 0) {
      setStatus({ type: "error", message: `Please select ${type.toUpperCase()} files first.` });
      return;
    }

    setLoading(true);
    setStatus(null);

    const formData = new FormData();
    formData.append("file", files[0]);

    try {
      const response = await fetch(`http://localhost:8000/upload/${type}`, {
        method: "POST",
        body: formData,
      });

      const data = await response.json();
      if (response.ok) {
        setStatus({ type: "success", message: data.message });
        fetchDocuments(); // Refresh list
      } else {
        setStatus({ type: "error", message: data.detail || "Upload failed." });
      }
    } catch (error) {
      setStatus({ type: "error", message: "Error connecting to backend." });
    } finally {
      setLoading(false);
    }
  };

  const handleAnalyze = async () => {
    if (!analysisFile || analysisFile.length === 0) {
      setStatus({ type: "error", message: "asdasdasd" });
      return;
    }

    setLoading(true);
    setStatus(null);
    setAnalysisResults(null);

    const formData = new FormData();
    formData.append("file", analysisFile[0]);

    try {
      const response = await fetch("http://localhost:8000/analyze/rfp", {
        method: "POST",
        body: formData,
      });

      const data = await response.json();
      if (response.ok) {
        setAnalysisResults(data);
        setStatus({ type: "success", message: "Analysis Complete" });
      } else {
        setStatus({ type: "error", message: data.detail || "Analysis failed." });
      }
    } catch (error) {
      setStatus({ type: "error", message: "Error connecting to backend." });
    } finally {
      setLoading(false);
    }
  }

  const handleDownload = async () => {
    if (!analysisResults?.generated_questions) return;

    try {
      const response = await fetch("http://localhost:8000/export/questions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ questions: analysisResults.generated_questions }),
      });

      if (response.ok) {
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = "prebid_questions.xlsx";
        document.body.appendChild(a);
        a.click();
        a.remove();
      } else {
        console.error("Export failed");
      }
    } catch (e) {
      console.error(e);
    }
  };

  return (
    <div className="min-h-screen bg-[#fcfcfd] text-slate-900 flex flex-col items-center justify-start pt-24 pb-12 px-8 font-(family-name:--font-geist-sans) transition-all">
      <header className="w-full max-w-4xl mb-8 text-center">
        <h1 className="text-4xl font-extrabold bg-linear-to-r from-blue-600 to-indigo-700 bg-clip-text text-transparent mb-4 tracking-tight">
          RFP Knowledge Assistant
        </h1>
        <div className="flex justify-center gap-4 mt-8">
          <button
            onClick={() => setActiveTab("ingest")}
            className={`px-5 py-2.5 rounded-xl font-semibold transition-all shadow-sm ${activeTab === 'ingest' ? 'bg-blue-600 text-white ring-2 ring-blue-600/20' : 'bg-white text-slate-600 hover:bg-slate-50 border border-slate-200'}`}
          >
            Phase 1: Ingestion
          </button>
          <button
            onClick={() => setActiveTab("analyze")}
            className={`px-5 py-2.5 rounded-xl font-semibold transition-all shadow-sm ${activeTab === 'analyze' ? 'bg-blue-600 text-white ring-2 ring-blue-600/20' : 'bg-white text-slate-600 hover:bg-slate-50 border border-slate-200'}`}
          >
            Phase 2: Analysis
          </button>
          <button
            onClick={() => window.location.href = '/process'}
            className="px-5 py-2.5 rounded-xl font-semibold transition-all shadow-sm bg-linear-to-r from-purple-600 to-indigo-600 text-white hover:from-purple-700 hover:to-indigo-700"
          >
            Sequential Process →
          </button>
          <button
            onClick={() => window.location.href = '/executive-summary'}
            className="px-5 py-2.5 rounded-xl font-semibold transition-all shadow-sm bg-linear-to-r from-emerald-600 to-teal-600 text-white hover:from-emerald-700 hover:to-teal-700"
          >
            Executive Summary →
          </button>
        </div>
      </header>

      {activeTab === "ingest" && (
        <>
          <main className="w-full max-w-4xl grid grid-cols-1 md:grid-cols-2 gap-8">
            {/* RFP Section */}
            <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-6 flex flex-col gap-4">
              <div className="flex items-center gap-3 mb-2">
                <div className="p-2 bg-blue-50 rounded-lg">
                  <FileText className="text-blue-600" size={24} />
                </div>
                <h2 className="text-xl font-bold text-slate-800">RFP PDFs</h2>
              </div>
              <p className="text-sm text-slate-500 mb-4 leading-relaxed">
                Upload PDF documents containing historical RFP content and requirements.
              </p>
              <input
                type="file"
                accept=".pdf"
                onChange={(e) => setRfpFiles(e.target.files)}
                className="block w-full text-sm text-slate-500
                  file:mr-4 file:py-2 file:px-4
                  file:rounded-full file:border-0
                  file:text-sm file:font-semibold
                  file:bg-blue-50 file:text-blue-600
                  hover:file:bg-blue-100 transition-all cursor-pointer"
              />
              <button
                onClick={() => handleUpload("rfp")}
                disabled={loading}
                className="w-full py-2.5 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white rounded-xl font-bold transition-all shadow-md active:scale-95 flex justify-center items-center gap-2"
              >
                {loading ? <Loader2 className="animate-spin" size={20} /> : <Upload size={20} />}
                Upload RFPs
              </button>
            </div>

            {/* Pre-Bid Section */}
            <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-6 flex flex-col gap-4">
              <div className="flex items-center gap-3 mb-2">
                <div className="p-2 bg-blue-50 rounded-lg">
                  <FileText className="text-blue-600" size={24} />
                </div>
                <h2 className="text-xl font-bold text-slate-800">Pre-Bid Excel</h2>
              </div>
              <p className="text-sm text-slate-500 mb-4 leading-relaxed">
                Upload Excel files (.xlsx, .xls) containing historical pre-bid questions and answers.
              </p>
              <input
                type="file"
                accept=".xlsx,.xls"
                onChange={(e) => setPrebidFiles(e.target.files)}
                className="block w-full text-sm text-slate-500
                  file:mr-4 file:py-2 file:px-4
                  file:rounded-full file:border-0
                  file:text-sm file:font-semibold
                  file:bg-blue-50 file:text-blue-600
                  hover:file:bg-blue-100 transition-all cursor-pointer"
              />
              <button
                onClick={() => handleUpload("prebid")}
                disabled={loading}
                className="w-full py-2.5 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white rounded-xl font-bold transition-all shadow-md active:scale-95 flex justify-center items-center gap-2"
              >
                {loading ? <Loader2 className="animate-spin" size={20} /> : <Upload size={20} />}
                Upload Pre-Bids
              </button>
            </div>
          </main>

          {/* Documents List */}
          <section className="w-full max-w-4xl mt-12 mb-12">
            <h3 className="text-xl font-bold mb-4 text-slate-800">Knowledge Base Content</h3>
            <div className="bg-white border border-slate-200 shadow-sm rounded-2xl overflow-hidden">
              {documents.length === 0 ? (
                <div className="p-8 text-center text-slate-400 font-medium">
                  No documents uploaded yet.
                </div>
              ) : (
                <div className="divide-y divide-slate-100">
                  {documents.map((doc, idx) => (
                    <div key={idx} className="p-4 flex items-center justify-between hover:bg-slate-50 transition-colors">
                      <div className="flex items-center gap-3">
                        <div className="p-2 rounded-lg bg-blue-50 text-blue-600">
                          <FileText size={18} />
                        </div>
                        <div>
                          <p className="font-semibold text-slate-800">{doc.name}</p>
                          <p className="text-xs text-slate-500 capitalize">{doc.type} Document • {(doc.size / 1024).toFixed(1)} KB</p>
                        </div>
                      </div>
                      <div className="flex items-center gap-3">
                        <span className="text-xs px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 font-medium border border-emerald-100">Indexed</span>
                        <button
                          onClick={() => handleDelete(doc.name)}
                          className="p-2 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition-all"
                          title="Delete Document"
                        >
                          <Trash2 size={16} />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </section>
        </>
      )}

      {activeTab === "analyze" && (
        <main className="w-full max-w-4xl flex flex-col gap-8">
          <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-6 flex flex-col gap-4">
            <div className="flex items-center gap-3 mb-2">
              <div className="p-2 bg-blue-50 rounded-lg">
                <FileText className="text-blue-600" size={24} />
              </div>
              <h2 className="text-xl font-bold text-slate-800">Target RFP Analysis</h2>
            </div>
            <p className="text-sm text-slate-500 mb-4 leading-relaxed">
              Upload a new RFP to identify functional/technical sections and retrieve relevant historical context.
            </p>
            <input
              type="file"
              accept=".pdf"
              onChange={(e) => setAnalysisFile(e.target.files)}
              className="block w-full text-sm text-slate-500
                  file:mr-4 file:py-2 file:px-4
                  file:rounded-full file:border-0
                  file:text-sm file:font-semibold
                  file:bg-blue-50 file:text-blue-600
                  hover:file:bg-blue-100 transition-all cursor-pointer"
            />
            <button
              onClick={handleAnalyze}
              disabled={loading}
              className="w-full py-2.5 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white rounded-xl font-bold transition-all shadow-md active:scale-95 flex justify-center items-center gap-2"
            >
              {loading ? <Loader2 className="animate-spin" size={20} /> : <Upload size={20} />}
              Start Analysis
            </button>
          </div>

          {analysisResults && (
            <div className="flex flex-col gap-8">
              {/* Exact Match Alert */}
              {analysisResults.matched_rfp && (
                <div className="bg-blue-50 border border-blue-200 rounded-xl p-4 flex items-center gap-4 animate-in fade-in slide-in-from-top-4 shadow-sm">
                  <div className="p-2 bg-blue-100 rounded-lg">
                    <FileText className="text-blue-600" size={20} />
                  </div>
                  <div>
                    <p className="font-bold text-blue-900">Exact Match Found</p>
                    <p className="text-sm text-blue-700">{analysisResults.message}</p>
                  </div>
                </div>
              )}

              {/* RAG Performance dashboard */}
              {analysisResults.analysis_details?.accuracy_metrics && (
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  <div className="bg-white border border-slate-200 p-5 rounded-2xl shadow-sm flex flex-col gap-1 items-center justify-center">
                    <span className="text-xs text-slate-400 uppercase font-black tracking-widest">Overall Accuracy</span>
                    <span className="text-3xl font-black text-blue-600">{analysisResults.analysis_details.accuracy_metrics.overall}%</span>
                  </div>
                  <div className="bg-white border border-slate-200 p-5 rounded-2xl shadow-sm flex flex-col gap-1 items-center justify-center">
                    <span className="text-xs text-slate-400 uppercase font-black tracking-widest">Retrieval Strength</span>
                    <span className="text-3xl font-black text-blue-600">{analysisResults.analysis_details.accuracy_metrics.retrieval_confidence}%</span>
                  </div>
                  <div className="bg-white border border-slate-200 p-5 rounded-2xl shadow-sm flex flex-col gap-1 items-center justify-center">
                    <span className="text-xs text-slate-400 uppercase font-black tracking-widest">Domain Relevance</span>
                    <span className="text-3xl font-black text-blue-600">{analysisResults.analysis_details.accuracy_metrics.domain_relevance}%</span>
                  </div>
                </div>
              )}

              {/* Generated Questions Section */}
              <div className="bg-white border border-slate-200 shadow-sm rounded-2xl p-6">
                <div className="flex items-center gap-3 mb-6">
                  <div className="p-2 bg-emerald-50 rounded-lg">
                    <CheckCircle className="text-emerald-600" size={24} />
                  </div>
                  <h2 className="text-2xl font-black bg-linear-to-r from-emerald-600 to-teal-700 bg-clip-text text-transparent">
                    Generated Pre-Bid Questions
                  </h2>
                  <button
                    onClick={handleDownload}
                    className="ml-auto flex items-center gap-2 bg-emerald-600 hover:bg-emerald-700 text-white px-5 py-2.5 rounded-xl font-bold transition-all shadow-md active:scale-95 text-sm"
                  >
                    <Upload className="rotate-180" size={16} /> Export Excel
                  </button>
                </div>
                <div className="grid grid-cols-1 gap-4">
                  {analysisResults.generated_questions.map((q: any, idx: number) => (
                    <div key={idx} className="bg-slate-50 border border-slate-200 p-4 rounded-xl hover:border-emerald-200 transition-colors shadow-sm">
                      <div className="flex justify-between items-start gap-4">
                        <div>
                          <p className="font-semibold text-slate-800 text-lg mb-2">{q.question}</p>
                          <div className="flex items-center gap-2 text-xs text-slate-500">
                            <span className="bg-slate-100 px-2 py-1 rounded-md border border-slate-200">Ref: {q.reference}</span>
                          </div>
                        </div>
                        <button className="text-slate-400 hover:text-slate-600 transition-colors" title="Copy">
                          <FileText size={16} />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <h3 className="text-2xl font-black text-slate-800">Detailed Analysis</h3>
              <div className="grid grid-cols-1 gap-6">
                {analysisResults.results?.map((chunk: any, idx: number) => (
                  <div key={idx} className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm">
                    <div className="flex justify-between items-start mb-4">
                      <span className="bg-slate-100 text-slate-600 text-xs font-bold px-2.5 py-1 rounded-lg border border-slate-200">
                        {chunk.section_heading}
                      </span>
                    </div>
                    <p className="text-slate-600 mb-6 text-sm leading-relaxed border-l-4 border-blue-500/30 pl-4">{chunk.chunk_text}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </main>
      )}

      {status && (
        <div className={`mt-8 p-4 rounded-2xl flex items-center gap-3 w-full max-w-4xl border shadow-sm animate-in fade-in slide-in-from-bottom-4 ${status.type === "success"
          ? "bg-emerald-50 border-emerald-200 text-emerald-700"
          : "bg-rose-50 border-rose-200 text-rose-700"
          }`}>
          {status.type === "success" ? <CheckCircle size={20} /> : <AlertCircle size={20} />}
          <p className="font-bold">{status.message}</p>
        </div>
      )}
    </div>
  );
}
