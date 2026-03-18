"use client";

import { useState } from "react";
import {
    Upload,
    FileText,
    Loader2,
    CheckCircle,
    AlertCircle,
    Building2,
    MapPin,
    Target,
    Award,
    ArrowLeft,
    Download,
    Sparkles,
    Globe,
    Shield,
    Users
} from "lucide-react";

interface BankDetails {
    bank_name: string;
    bank_short_name: string;
    bank_type: string;
    bank_location: string;
    bank_description: string;
    bank_vision: string;
    project_scope: string;
    project_objectives: string;
    required_modules: string[];
    deployment_preference: string;
    timeline_mentioned: string;
    regulatory_context: string;
}

interface ExecutiveSummaryData {
    title: string;
    bank_name: string;
    content: string;
    metadata: {
        generated_at: string;
        modules_proposed: string[];
        jmr_profile_source: string;
        client_references_count: number;
    };
}

export default function ExecutiveSummaryPage() {
    const [file, setFile] = useState<File | null>(null);
    const [loading, setLoading] = useState(false);
    const [extractingDetails, setExtractingDetails] = useState(false);
    const [generatingSummary, setGeneratingSummary] = useState(false);
    const [status, setStatus] = useState<{ type: "success" | "error"; message: string } | null>(null);
    const [bankDetails, setBankDetails] = useState<BankDetails | null>(null);
    const [executiveSummary, setExecutiveSummary] = useState<ExecutiveSummaryData | null>(null);
    const [allocatedModules, setAllocatedModules] = useState<any[]>([]);

    const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files[0]) {
            setFile(e.target.files[0]);
            setBankDetails(null);
            setExecutiveSummary(null);
            setStatus(null);
        }
    };

    const handleExtractBankDetails = async () => {
        if (!file) {
            setStatus({ type: "error", message: "Please upload an RFP document first" });
            return;
        }

        setExtractingDetails(true);
        setStatus(null);

        const formData = new FormData();
        formData.append("file", file);

        try {
            const response = await fetch("http://localhost:8000/process/extract-bank-details", {
                method: "POST",
                body: formData,
            });

            if (response.ok) {
                const data = await response.json();
                setBankDetails(data.bank_details);
                setStatus({ type: "success", message: "Bank details extracted successfully!" });
            } else {
                const errorData = await response.json();
                setStatus({ type: "error", message: errorData.detail || "Failed to extract bank details" });
            }
        } catch (error) {
            setStatus({ type: "error", message: "Failed to connect to backend" });
        } finally {
            setExtractingDetails(false);
        }
    };

    const handleGenerateExecutiveSummary = async () => {
        if (!file || !bankDetails) {
            setStatus({ type: "error", message: "Please extract bank details first" });
            return;
        }

        setGeneratingSummary(true);
        setStatus(null);

        const formData = new FormData();
        formData.append("file", file);
        formData.append("bank_details", JSON.stringify(bankDetails));
        // Use the required modules from extracted bank details as allocated modules
        const modules = bankDetails.required_modules.map((m, idx) => ({
            module: m,
            requirement_id: `REQ-${idx + 1}`,
            requirement: `${m} module implementation`
        }));
        formData.append("allocated_modules", JSON.stringify(modules));
        setAllocatedModules(modules);

        try {
            const response = await fetch("http://localhost:8000/process/executive-summary", {
                method: "POST",
                body: formData,
            });

            if (response.ok) {
                const data = await response.json();
                setExecutiveSummary(data.executive_summary);
                setStatus({ type: "success", message: "Executive Summary generated successfully!" });
            } else {
                const errorData = await response.json();
                setStatus({ type: "error", message: errorData.detail || "Failed to generate executive summary" });
            }
        } catch (error) {
            setStatus({ type: "error", message: "Failed to connect to backend" });
        } finally {
            setGeneratingSummary(false);
        }
    };

    const handleDownload = async (format: "docx" | "pdf") => {
        if (!executiveSummary || !bankDetails) return;

        try {
            const response = await fetch("http://localhost:8000/export/executive-summary", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    bank_name: bankDetails.bank_name,
                    content: executiveSummary.content,
                    metadata: executiveSummary.metadata,
                    format: format,
                }),
            });

            if (response.ok) {
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.href = url;
                a.download = `Executive_Summary_${bankDetails.bank_name.replace(/\s+/g, "_")}.${format}`;
                document.body.appendChild(a);
                a.click();
                a.remove();
                window.URL.revokeObjectURL(url);
            } else {
                setStatus({ type: "error", message: `Failed to export as ${format.toUpperCase()}` });
            }
        } catch (error) {
            setStatus({ type: "error", message: "Failed to download document" });
        }
    };

    return (
        <div className="min-h-screen bg-linear-to-br from-slate-50 via-blue-50 to-indigo-50 text-slate-900 flex flex-col items-center justify-start pt-12 pb-12 px-8">
            {/* Header */}
            <header className="w-full max-w-5xl mb-8">
                <button
                    onClick={() => window.location.href = '/'}
                    className="flex items-center gap-2 text-slate-600 hover:text-slate-900 mb-6 transition-colors"
                >
                    <ArrowLeft size={20} />
                    Back to Home
                </button>
                <div className="text-center">
                    <div className="inline-flex items-center gap-2 bg-blue-100 text-blue-700 px-4 py-2 rounded-full text-sm font-semibold mb-4">
                        <Sparkles size={16} />
                        AI-Powered Document Generation
                    </div>
                    <h1 className="text-4xl font-extrabold bg-linear-to-r from-blue-600 via-indigo-600 to-purple-600 bg-clip-text text-transparent mb-3 tracking-tight">
                        Executive Summary Generator
                    </h1>
                    <p className="text-slate-600 max-w-2xl mx-auto">
                        Upload an RFP document to automatically extract client details and generate a professional executive summary tailored for JMR Infotech proposals.
                    </p>
                </div>
            </header>

            <main className="w-full max-w-5xl">
                {/* Step 1: Upload RFP */}
                <div className="bg-white border border-slate-200 shadow-lg rounded-2xl p-8 mb-6">
                    <div className="flex items-center gap-3 mb-6">
                        <div className="w-10 h-10 rounded-full bg-blue-100 flex items-center justify-center text-blue-700 font-bold">1</div>
                        <h2 className="text-xl font-bold text-slate-800">Upload RFP Document</h2>
                    </div>

                    <div className="border-2 border-dashed border-slate-200 rounded-xl p-8 text-center hover:border-blue-400 transition-colors mb-6">
                        <input
                            type="file"
                            accept=".pdf"
                            onChange={handleFileSelect}
                            className="hidden"
                            id="rfp-upload"
                        />
                        <label htmlFor="rfp-upload" className="cursor-pointer">
                            <Upload className="mx-auto mb-4 text-slate-400" size={48} />
                            {file ? (
                                <div className="flex items-center justify-center gap-3">
                                    <FileText className="text-blue-600" size={24} />
                                    <span className="text-lg font-semibold text-blue-700">{file.name}</span>
                                    <span className="text-sm text-slate-500">({(file.size / 1024).toFixed(1)} KB)</span>
                                </div>
                            ) : (
                                <>
                                    <p className="text-slate-600 font-medium mb-1">Click to upload or drag and drop</p>
                                    <p className="text-sm text-slate-400">PDF files only</p>
                                </>
                            )}
                        </label>
                    </div>

                    <button
                        onClick={handleExtractBankDetails}
                        disabled={!file || extractingDetails}
                        className="w-full py-3 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed text-white rounded-xl font-bold transition-all shadow-lg flex justify-center items-center gap-2"
                    >
                        {extractingDetails ? (
                            <>
                                <Loader2 className="animate-spin" size={20} />
                                Extracting Client Details...
                            </>
                        ) : (
                            <>
                                <Target size={20} />
                                Extract Client Details
                            </>
                        )}
                    </button>
                </div>

                {/* Step 2: Bank Details (shown after extraction) */}
                {bankDetails && (
                    <div className="bg-white border border-slate-200 shadow-lg rounded-2xl p-8 mb-6 animate-in fade-in slide-in-from-bottom-4">
                        <div className="flex items-center gap-3 mb-6">
                            <div className="w-10 h-10 rounded-full bg-emerald-100 flex items-center justify-center text-emerald-700 font-bold">2</div>
                            <h2 className="text-xl font-bold text-slate-800">Extracted Client Information</h2>
                            <CheckCircle className="ml-auto text-emerald-500" size={24} />
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-8">
                            {/* Bank Identity */}
                            <div className="bg-blue-50 border border-blue-100 p-5 rounded-xl">
                                <div className="flex items-center gap-2 mb-3">
                                    <Building2 className="text-blue-600" size={20} />
                                    <h3 className="font-bold text-blue-800">Organization</h3>
                                </div>
                                <p className="text-xl font-bold text-slate-800 mb-1">{bankDetails.bank_name}</p>
                                <p className="text-sm text-slate-600">{bankDetails.bank_type}</p>
                            </div>

                            {/* Location */}
                            <div className="bg-indigo-50 border border-indigo-100 p-5 rounded-xl">
                                <div className="flex items-center gap-2 mb-3">
                                    <MapPin className="text-indigo-600" size={20} />
                                    <h3 className="font-bold text-indigo-800">Location</h3>
                                </div>
                                <p className="text-lg font-semibold text-slate-800">{bankDetails.bank_location}</p>
                            </div>

                            {/* Project Scope */}
                            <div className="bg-slate-50 border border-slate-200 p-5 rounded-xl md:col-span-2">
                                <div className="flex items-center gap-2 mb-3">
                                    <Target className="text-slate-600" size={20} />
                                    <h3 className="font-bold text-slate-800">Project Scope</h3>
                                </div>
                                <p className="text-slate-700">{bankDetails.project_scope}</p>
                            </div>

                            {/* Required Modules */}
                            <div className="bg-purple-50 border border-purple-100 p-5 rounded-xl md:col-span-2">
                                <div className="flex items-center gap-2 mb-3">
                                    <Shield className="text-purple-600" size={20} />
                                    <h3 className="font-bold text-purple-800">Required Modules</h3>
                                </div>
                                <div className="flex flex-wrap gap-2">
                                    {bankDetails.required_modules.map((module, idx) => (
                                        <span key={idx} className="bg-white px-3 py-1.5 rounded-lg text-sm font-semibold text-purple-800 border border-purple-200 shadow-sm">
                                            {module}
                                        </span>
                                    ))}
                                </div>
                            </div>
                        </div>

                        <button
                            onClick={handleGenerateExecutiveSummary}
                            disabled={generatingSummary}
                            className="w-full py-4 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed text-white rounded-xl font-bold transition-all shadow-lg flex justify-center items-center gap-2 text-lg"
                        >
                            {generatingSummary ? (
                                <>
                                    <Loader2 className="animate-spin" size={24} />
                                    Generating Executive Summary...
                                </>
                            ) : (
                                <>
                                    <Sparkles size={24} />
                                    Generate Executive Summary
                                </>
                            )}
                        </button>
                    </div>
                )}

                {/* Step 3: Executive Summary (shown after generation) */}
                {executiveSummary && (
                    <div className="bg-white border border-slate-200 shadow-lg rounded-2xl p-8 mb-6 animate-in fade-in slide-in-from-bottom-4">
                        <div className="flex items-center gap-3 mb-6">
                            <div className="w-10 h-10 rounded-full bg-blue-100 flex items-center justify-center text-blue-700 font-bold">3</div>
                            <h2 className="text-xl font-bold text-slate-800">Generated Executive Summary</h2>
                            <div className="ml-auto flex gap-2">
                                <button
                                    onClick={() => handleDownload("docx")}
                                    className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg text-sm font-bold transition-all"
                                >
                                    <Download size={16} />
                                    DOCX
                                </button>
                                <button
                                    onClick={() => handleDownload("pdf")}
                                    className="flex items-center gap-2 bg-rose-600 hover:bg-rose-700 text-white px-4 py-2 rounded-lg text-sm font-bold transition-all"
                                >
                                    <Download size={16} />
                                    PDF
                                </button>
                            </div>
                        </div>

                        {/* JMR Profile Info */}
                        <div className="bg-slate-50 border border-slate-200 p-4 rounded-xl mb-6">
                            <div className="flex items-center gap-4 text-sm">
                                <div className="flex items-center gap-2">
                                    <Globe className="text-blue-600" size={16} />
                                    <span className="text-slate-700 font-medium">Source: {executiveSummary.metadata.jmr_profile_source}</span>
                                </div>
                                <div className="flex items-center gap-2">
                                    <Users className="text-blue-600" size={16} />
                                    <span className="text-slate-700 font-medium">{executiveSummary.metadata.client_references_count} Client References</span>
                                </div>
                                <div className="flex items-center gap-2">
                                    <Award className="text-blue-600" size={16} />
                                    <span className="text-slate-700 font-medium">{executiveSummary.metadata.modules_proposed.length} Modules Proposed</span>
                                </div>
                            </div>
                        </div>

                        {/* Executive Summary Title */}
                        <div className="bg-blue-600 text-white p-4 rounded-t-xl">
                            <h3 className="text-xl font-bold text-center">{executiveSummary.title}</h3>
                            <p className="text-center text-blue-200 text-sm">Proposal for {executiveSummary.bank_name}</p>
                        </div>

                        {/* Executive Summary Content */}
                        <div className="bg-white border-x border-b border-slate-200 p-6 rounded-b-xl">
                            <div className="prose prose-slate max-w-none">
                                {executiveSummary.content.split('\n\n').map((paragraph, idx) => (
                                    <p key={idx} className="text-slate-700 leading-relaxed mb-4 text-justify">
                                        {paragraph}
                                    </p>
                                ))}
                            </div>
                        </div>

                        {/* Metadata Footer */}
                        <div className="mt-4 text-center text-xs text-slate-400">
                            Generated on {new Date(executiveSummary.metadata.generated_at).toLocaleString()}
                        </div>
                    </div>
                )}
            </main>

            {/* Status Messages */}
            {status && (
                <div className={`fixed bottom-8 left-1/2 -translate-x-1/2 p-4 rounded-2xl flex items-center gap-3 border shadow-xl animate-in fade-in slide-in-from-bottom-4 ${status.type === "success"
                    ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                    : "bg-rose-50 text-rose-800 border-rose-200"
                    }`}
                >
                    {status.type === "success" ? (
                        <CheckCircle className="text-emerald-600" size={24} />
                    ) : (
                        <AlertCircle className="text-rose-600" size={24} />
                    )}
                    <p className="font-medium">{status.message}</p>
                </div>
            )}
        </div>
    );
}
