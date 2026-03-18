"use client";

import { useState } from "react";
import { Upload, FileText, CheckCircle, AlertCircle, Loader2, ChevronRight, ArrowRight, Sparkles } from "lucide-react";

type ProcessStep = "upload" | "classify" | "extract" | "analyze" | "allocate" | "scope" | "executive" | "complete";

interface Classification {
    type: string;
    confidence: number;
    upgrade_score: number;
    new_score: number;
    evidence: string[];
}

interface ModuleData {
    detected: boolean;
    confidence: string;
    signature_matches: string[];
    keyword_matches: string[];
    versions: string[];
    has_customizations: boolean;
    has_gaps: boolean;
    description: string;
}

interface AllocatedModule {
    module_name: string;
    allocated: boolean;
    confidence: string;
    match_score: number;
    signature_matches: string[];
    keyword_matches: string[];
    total_keyword_matches: number;
    justification: string;
    description: string;
}

export default function ProcessPage() {
    const [currentStep, setCurrentStep] = useState<ProcessStep>("upload");
    const [file, setFile] = useState<FileList | null>(null);
    const [loading, setLoading] = useState(false);
    const [status, setStatus] = useState<{ type: "success" | "error"; message: string } | null>(null);

    // Results from each step
    const [classification, setClassification] = useState<Classification | null>(null);
    const [existingModules, setExistingModules] = useState<any>(null);
    const [requirementsAnalysis, setRequirementsAnalysis] = useState<any>(null);
    const [allocatedModules, setAllocatedModules] = useState<AllocatedModule[]>([]);
    const [scopeSummary, setScopeSummary] = useState<any>(null);

    const steps = [
        { id: "upload", label: "Upload", icon: Upload },
        { id: "classify", label: "Classify", icon: FileText },
        { id: "extract", label: "Extract", icon: CheckCircle },
        { id: "allocate", label: "Allocate", icon: ChevronRight },
        { id: "scope", label: "Scope", icon: FileText },
    ];

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        setFile(e.target.files);
    };

    const handleClassify = async () => {
        if (!file || file.length === 0) {
            setStatus({ type: "error", message: "Please select a PDF file first" });
            return;
        }

        setLoading(true);
        setStatus(null);

        const formData = new FormData();
        formData.append("file", file[0]);

        try {
            const response = await fetch("http://localhost:8000/process/classify", {
                method: "POST",
                body: formData,
            });

            const data = await response.json();
            if (response.ok) {
                setClassification(data.classification);
                setStatus({ type: "success", message: data.message });
                setCurrentStep("extract");
            } else {
                setStatus({ type: "error", message: data.detail || "Classification failed" });
            }
        } catch (error) {
            setStatus({ type: "error", message: "Error connecting to backend" });
        } finally {
            setLoading(false);
        }
    };

    const handleExtractOrAnalyze = async () => {
        if (!file || !classification) return;

        setLoading(true);
        setStatus(null);

        const formData = new FormData();
        formData.append("file", file[0]);

        try {
            let endpoint = "";
            if (classification.type === "upgrade") {
                endpoint = "http://localhost:8000/process/extract-modules";
            } else if (classification.type === "new_implementation") {
                endpoint = "http://localhost:8000/process/analyze-requirements";
            } else {
                // Unknown - run both
                endpoint = "http://localhost:8000/process/extract-modules";
            }

            const response = await fetch(endpoint, {
                method: "POST",
                body: formData,
            });

            const data = await response.json();
            if (response.ok) {
                if (classification.type === "upgrade") {
                    setExistingModules(data.extraction_result);
                } else {
                    setRequirementsAnalysis(data.analysis_result);
                }
                setStatus({ type: "success", message: data.message });
                setCurrentStep("allocate");
            } else {
                setStatus({ type: "error", message: data.detail || "Processing failed" });
            }
        } catch (error) {
            setStatus({ type: "error", message: "Error connecting to backend" });
        } finally {
            setLoading(false);
        }
    };

    const handleAllocateModules = async () => {
        if (!file) return;

        setLoading(true);
        setStatus(null);

        const formData = new FormData();
        formData.append("file", file[0]);

        try {
            const response = await fetch("http://localhost:8000/process/allocate-modules", {
                method: "POST",
                body: formData,
            });

            const data = await response.json();
            if (response.ok) {
                setAllocatedModules(data.allocated_modules);
                setStatus({ type: "success", message: data.message });
                setCurrentStep("scope");
            } else {
                setStatus({ type: "error", message: data.detail || "Module allocation failed" });
            }
        } catch (error) {
            setStatus({ type: "error", message: "Error connecting to backend" });
        } finally {
            setLoading(false);
        }
    };

    const handleCompleteProcess = async () => {
        if (!file || file.length === 0) {
            setStatus({ type: "error", message: "Please select a PDF file first" });
            return;
        }

        setLoading(true);
        setStatus(null);

        const formData = new FormData();
        formData.append("file", file[0]);

        try {
            const response = await fetch("http://localhost:8000/process/complete", {
                method: "POST",
                body: formData,
            });

            const data = await response.json();
            if (response.ok) {
                setClassification(data.step_3_classification);
                setExistingModules(data.step_4_existing_modules);
                setRequirementsAnalysis(data.step_5_requirements_analysis);
                setAllocatedModules(data.step_6_module_allocation.allocated_modules);
                setScopeSummary(data.step_7_scope_summary);
                setStatus({ type: "success", message: data.message });
                setCurrentStep("complete");
            } else {
                setStatus({ type: "error", message: data.detail || "Process failed" });
            }
        } catch (error) {
            setStatus({ type: "error", message: "Error connecting to backend" });
        } finally {
            setLoading(false);
        }
    };

    const handleDownloadModules = async () => {
        if (!allocatedModules || allocatedModules.length === 0) {
            setStatus({ type: "error", message: "No modules to export" });
            return;
        }

        try {
            const response = await fetch("http://localhost:8000/export/modules", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    modules: allocatedModules,
                    filename: `allocated_modules_${new Date().toISOString().split('T')[0]}.xlsx`
                }),
            });

            if (response.ok) {
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.href = url;
                a.download = `allocated_modules_${new Date().toISOString().split('T')[0]}.xlsx`;
                document.body.appendChild(a);
                a.click();
                a.remove();
                window.URL.revokeObjectURL(url);
                setStatus({ type: "success", message: "Modules exported successfully!" });
            } else {
                const errorData = await response.json();
                setStatus({ type: "error", message: errorData.detail || "Export failed" });
            }
        } catch (e) {
            console.error(e);
            setStatus({ type: "error", message: "Error exporting modules" });
        }
    };

    const handleGenerateScope = async () => {
        if (!file) return;

        setLoading(true);
        setStatus(null);

        const formData = new FormData();
        formData.append("file", file[0]);

        try {
            const response = await fetch("http://localhost:8000/process/generate-scope", {
                method: "POST",
                body: formData,
            });

            const data = await response.json();
            if (response.ok) {
                setScopeSummary(data.scope_result);
                setStatus({ type: "success", message: data.message });
                setCurrentStep("executive");
            } else {
                setStatus({ type: "error", message: data.detail || "Scope generation failed" });
            }
        } catch (error) {
            setStatus({ type: "error", message: "Error connecting to backend" });
        } finally {
            setLoading(false);
        }
    };

    const handleDownloadScope = async (format: "docx" | "pdf") => {
        if (!scopeSummary) {
            setStatus({ type: "error", message: "No scope summary to download" });
            return;
        }

        try {
            const response = await fetch("http://localhost:8000/export/scope", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    title: scopeSummary.title,
                    content: scopeSummary.content,
                    format: format
                }),
            });

            if (response.ok) {
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.href = url;
                a.download = `Project_Scope_${new Date().getTime()}.${format}`;
                document.body.appendChild(a);
                a.click();
                a.remove();
                window.URL.revokeObjectURL(url);
                setStatus({ type: "success", message: `Scope downloaded as ${format.toUpperCase()}` });
            } else {
                const errorData = await response.json();
                setStatus({ type: "error", message: errorData.detail || "Export failed" });
            }
        } catch (e) {
            console.error(e);
            setStatus({ type: "error", message: "Error downloading scope" });
        }
    };


    return (
        <div className="min-h-screen bg-linear-to-br from-slate-50 via-blue-50 to-indigo-50 text-slate-900 flex flex-col items-center justify-start pt-16 pb-12 px-8">
            <header className="w-full max-w-6xl mb-12 text-center">
                <h1 className="text-5xl font-extrabold bg-linear-to-r from-blue-600 via-indigo-600 to-purple-600 bg-clip-text text-transparent mb-4 tracking-tight">
                    Sequential Process Setup
                </h1>
                <p className="text-slate-600 text-lg">
                    Classify, Analyze, and Allocate OFS Modules
                </p>

                {/* Progress Steps */}
                <div className="flex justify-center items-center gap-4 mt-8">
                    {steps.map((step, idx) => (
                        <div key={step.id} className="flex items-center">
                            <div className={`flex flex-col items-center ${currentStep === step.id ? 'scale-110' : ''
                                } transition-all`}>
                                <div className={`p-3 rounded-xl ${currentStep === step.id
                                    ? 'bg-blue-600 text-white shadow-lg'
                                    : 'bg-white text-slate-400 border border-slate-200'
                                    } transition-all`}>
                                    <step.icon size={20} />
                                </div>
                                <span className={`text-xs mt-2 font-semibold ${currentStep === step.id ? 'text-blue-600' : 'text-slate-400'
                                    }`}>
                                    {step.label}
                                </span>
                            </div>
                            {idx < steps.length - 1 && (
                                <ArrowRight className="text-slate-300 mx-2" size={20} />
                            )}
                        </div>
                    ))}
                </div>
            </header>

            <main className="w-full max-w-6xl">
                {/* Upload Step */}
                {currentStep === "upload" && (
                    <div className="bg-white border border-slate-200 shadow-xl rounded-3xl p-8">
                        <div className="flex items-center gap-4 mb-6">
                            <div className="p-3 bg-blue-50 rounded-xl">
                                <Upload className="text-blue-600" size={28} />
                            </div>
                            <div>
                                <h2 className="text-2xl font-bold text-slate-800">Upload RFP Document</h2>
                                <p className="text-slate-500">Select a PDF file to begin the sequential process</p>
                            </div>
                        </div>

                        <input
                            type="file"
                            accept=".pdf"
                            onChange={handleFileChange}
                            className="block w-full text-sm text-slate-500 mb-6
                file:mr-4 file:py-3 file:px-6
                file:rounded-full file:border-0
                file:text-sm file:font-semibold
                file:bg-blue-50 file:text-blue-600
                hover:file:bg-blue-100 transition-all cursor-pointer"
                        />

                        <div className="flex gap-4">
                            <button
                                onClick={() => {
                                    if (file) {
                                        setCurrentStep("classify");
                                    } else {
                                        setStatus({ type: "error", message: "Please select a file first" });
                                    }
                                }}
                                disabled={!file}
                                className="flex-1 py-3 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed text-white rounded-xl font-bold transition-all shadow-lg active:scale-95 flex justify-center items-center gap-2"
                            >
                                Continue to Classification
                                <ChevronRight size={20} />
                            </button>

                            <button
                                onClick={handleCompleteProcess}
                                disabled={loading || !file}
                                className="flex-1 py-3 bg-linear-to-r from-purple-600 to-indigo-600 hover:from-purple-700 hover:to-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed text-white rounded-xl font-bold transition-all shadow-lg active:scale-95 flex justify-center items-center gap-2"
                            >
                                {loading ? <Loader2 className="animate-spin" size={20} /> : <CheckCircle size={20} />}
                                Run Complete Process
                            </button>
                        </div>
                    </div>
                )}

                {/* Classification Step */}
                {currentStep === "classify" && (
                    <div className="bg-white border border-slate-200 shadow-xl rounded-3xl p-8">
                        <div className="flex items-center gap-4 mb-6">
                            <div className="p-3 bg-indigo-50 rounded-xl">
                                <FileText className="text-indigo-600" size={28} />
                            </div>
                            <div>
                                <h2 className="text-2xl font-bold text-slate-800">Step 3: Document Classification</h2>
                                <p className="text-slate-500">Determine if this is an Upgrade or New Implementation</p>
                            </div>
                        </div>

                        {!classification ? (
                            <button
                                onClick={handleClassify}
                                disabled={loading}
                                className="w-full py-3 bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white rounded-xl font-bold transition-all shadow-lg active:scale-95 flex justify-center items-center gap-2"
                            >
                                {loading ? <Loader2 className="animate-spin" size={20} /> : <FileText size={20} />}
                                Classify Document
                            </button>
                        ) : (
                            <div className="space-y-6">
                                <div className={`p-6 rounded-2xl border-2 ${classification.type === 'upgrade'
                                    ? 'bg-amber-50 border-amber-300'
                                    : classification.type === 'new_implementation'
                                        ? 'bg-emerald-50 border-emerald-300'
                                        : 'bg-slate-50 border-slate-300'
                                    }`}>
                                    <h3 className="text-xl font-bold mb-2">
                                        Classification: <span className="capitalize">{classification.type.replace('_', ' ')}</span>
                                    </h3>
                                    <p className="text-sm mb-4">Confidence: {(classification.confidence * 100).toFixed(0)}%</p>
                                    <div className="grid grid-cols-2 gap-4 mb-4">
                                        <div className="bg-white p-4 rounded-xl">
                                            <p className="text-xs text-slate-500 mb-1">Upgrade Score</p>
                                            <p className="text-2xl font-bold text-amber-600">{classification.upgrade_score}</p>
                                        </div>
                                        <div className="bg-white p-4 rounded-xl">
                                            <p className="text-xs text-slate-500 mb-1">New Implementation Score</p>
                                            <p className="text-2xl font-bold text-emerald-600">{classification.new_score}</p>
                                        </div>
                                    </div>
                                    {classification.evidence.length > 0 && (
                                        <div>
                                            <p className="font-semibold mb-2">Evidence:</p>
                                            <ul className="space-y-1">
                                                {classification.evidence.slice(0, 3).map((ev, idx) => (
                                                    <li key={idx} className="text-sm text-slate-600 bg-white p-2 rounded">
                                                        "{ev.substring(0, 100)}..."
                                                    </li>
                                                ))}
                                            </ul>
                                        </div>
                                    )}
                                </div>

                                <button
                                    onClick={() => setCurrentStep("extract")}
                                    className="w-full py-3 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl font-bold transition-all shadow-lg active:scale-95 flex justify-center items-center gap-2"
                                >
                                    Continue to Next Step
                                    <ChevronRight size={20} />
                                </button>
                            </div>
                        )}
                    </div>
                )}

                {/* Extract/Analyze Step */}
                {currentStep === "extract" && classification && (
                    <div className="bg-white border border-slate-200 shadow-xl rounded-3xl p-8">
                        <div className="flex items-center gap-4 mb-6">
                            <div className="p-3 bg-purple-50 rounded-xl">
                                <CheckCircle className="text-purple-600" size={28} />
                            </div>
                            <div>
                                <h2 className="text-2xl font-bold text-slate-800">
                                    {classification.type === 'upgrade' ? 'Step 4: Extract Existing Modules' : 'Step 5: Analyze Requirements'}
                                </h2>
                                <p className="text-slate-500">
                                    {classification.type === 'upgrade'
                                        ? 'Identify current modules, versions, and customizations'
                                        : 'Map requirements to capabilities and use cases'}
                                </p>
                            </div>
                        </div>

                        {!existingModules && !requirementsAnalysis ? (
                            <button
                                onClick={handleExtractOrAnalyze}
                                disabled={loading}
                                className="w-full py-3 bg-purple-600 hover:bg-purple-700 disabled:opacity-50 text-white rounded-xl font-bold transition-all shadow-lg active:scale-95 flex justify-center items-center gap-2"
                            >
                                {loading ? <Loader2 className="animate-spin" size={20} /> : <CheckCircle size={20} />}
                                {classification.type === 'upgrade' ? 'Extract Modules' : 'Analyze Requirements'}
                            </button>
                        ) : (
                            <div className="space-y-6">
                                {/* Existing Modules Display */}
                                {existingModules && (
                                    <div className="space-y-4">
                                        <div className="bg-amber-50 border border-amber-200 p-4 rounded-xl">
                                            <h3 className="font-bold text-lg mb-2">Found {existingModules.total_modules_found} Existing Modules</h3>
                                        </div>
                                        <div className="grid grid-cols-1 gap-4 max-h-96 overflow-y-auto">
                                            {Object.entries(existingModules.modules).map(([moduleName, data]: [string, any]) => (
                                                <div key={moduleName} className="bg-slate-50 border border-slate-200 p-4 rounded-xl">
                                                    <h4 className="font-bold text-slate-800 mb-2">{moduleName}</h4>
                                                    <div className="flex gap-2 mb-2">
                                                        <span className={`text-xs px-2 py-1 rounded-full ${data.confidence === 'high' ? 'bg-emerald-100 text-emerald-700' : 'bg-blue-100 text-blue-700'
                                                            }`}>
                                                            {data.confidence} confidence
                                                        </span>
                                                        {data.has_customizations && (
                                                            <span className="text-xs px-2 py-1 rounded-full bg-purple-100 text-purple-700">
                                                                Customized
                                                            </span>
                                                        )}
                                                        {data.has_gaps && (
                                                            <span className="text-xs px-2 py-1 rounded-full bg-rose-100 text-rose-700">
                                                                Has Gaps
                                                            </span>
                                                        )}
                                                    </div>
                                                    <p className="text-xs text-slate-600">{data.description}</p>
                                                </div>
                                            ))}
                                        </div>
                                    </div>
                                )}

                                {/* Requirements Analysis Display */}
                                {requirementsAnalysis && (
                                    <div className="space-y-4">
                                        <div className="bg-emerald-50 border border-emerald-200 p-4 rounded-xl">
                                            <h3 className="font-bold text-lg mb-2">Requirements Analysis Complete</h3>
                                            <div className="grid grid-cols-3 gap-4 mt-4">
                                                <div className="bg-white p-3 rounded-lg">
                                                    <p className="text-xs text-slate-500">Use Cases</p>
                                                    <p className="text-2xl font-bold text-emerald-600">{requirementsAnalysis.total_use_cases}</p>
                                                </div>
                                                <div className="bg-white p-3 rounded-lg">
                                                    <p className="text-xs text-slate-500">Compliance Areas</p>
                                                    <p className="text-2xl font-bold text-blue-600">{requirementsAnalysis.total_compliance_areas}</p>
                                                </div>
                                                <div className="bg-white p-3 rounded-lg">
                                                    <p className="text-xs text-slate-500">Integrations</p>
                                                    <p className="text-2xl font-bold text-purple-600">{requirementsAnalysis.total_integrations}</p>
                                                </div>
                                            </div>
                                        </div>

                                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                            {Object.keys(requirementsAnalysis.use_cases).length > 0 && (
                                                <div className="bg-slate-50 border border-slate-200 p-4 rounded-xl">
                                                    <h4 className="font-bold mb-2">Identified Use Cases</h4>
                                                    <ul className="space-y-1">
                                                        {Object.keys(requirementsAnalysis.use_cases).map((useCase) => (
                                                            <li key={useCase} className="text-sm text-slate-600 capitalize">
                                                                • {useCase.replace('_', ' ')}
                                                            </li>
                                                        ))}
                                                    </ul>
                                                </div>
                                            )}

                                            {Object.keys(requirementsAnalysis.compliance_needs).length > 0 && (
                                                <div className="bg-slate-50 border border-slate-200 p-4 rounded-xl">
                                                    <h4 className="font-bold mb-2">Compliance Requirements</h4>
                                                    <ul className="space-y-1">
                                                        {Object.keys(requirementsAnalysis.compliance_needs).map((comp) => (
                                                            <li key={comp} className="text-sm text-slate-600 capitalize">
                                                                • {comp.replace('_', ' ')}
                                                            </li>
                                                        ))}
                                                    </ul>
                                                </div>
                                            )}
                                        </div>
                                    </div>
                                )}

                                <button
                                    onClick={() => setCurrentStep("allocate")}
                                    className="w-full py-3 bg-purple-600 hover:bg-purple-700 text-white rounded-xl font-bold transition-all shadow-lg active:scale-95 flex justify-center items-center gap-2"
                                >
                                    Continue to Module Allocation
                                    <ChevronRight size={20} />
                                </button>
                            </div>
                        )}
                    </div>
                )}

                {/* Module Allocation Step */}
                {currentStep === "allocate" && (
                    <div className="bg-white border border-slate-200 shadow-xl rounded-3xl p-8">
                        <div className="flex items-center gap-4 mb-6">
                            <div className="p-3 bg-emerald-50 rounded-xl">
                                <ChevronRight className="text-emerald-600" size={28} />
                            </div>
                            <div>
                                <h2 className="text-2xl font-bold text-slate-800">Step 6: Module Allocation</h2>
                                <p className="text-slate-500">Assign appropriate OFS modules based on requirements</p>
                            </div>
                        </div>

                        {allocatedModules.length === 0 ? (
                            <button
                                onClick={handleAllocateModules}
                                disabled={loading}
                                className="w-full py-3 bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white rounded-xl font-bold transition-all shadow-lg active:scale-95 flex justify-center items-center gap-2"
                            >
                                {loading ? <Loader2 className="animate-spin" size={20} /> : <ChevronRight size={20} />}
                                Allocate Modules
                            </button>
                        ) : (
                            <div className="space-y-6">
                                <div className="bg-emerald-50 border border-emerald-200 p-6 rounded-xl flex justify-between items-center">
                                    <div>
                                        <h3 className="font-bold text-xl mb-1">Allocated {allocatedModules.length} Modules</h3>
                                        <p className="text-sm text-slate-600">Based on document requirements and technical analysis</p>
                                    </div>
                                    <button
                                        onClick={handleDownloadModules}
                                        className="flex items-center gap-2 bg-emerald-600 hover:bg-emerald-700 text-white px-6 py-3 rounded-xl font-bold transition-all shadow-lg active:scale-95"
                                    >
                                        <Upload className="rotate-180" size={18} />
                                        Download Excel
                                    </button>
                                </div>

                                <div className="grid grid-cols-1 gap-4 max-h-150 overflow-y-auto pr-2">
                                    {allocatedModules.map((module, idx) => (
                                        <div key={idx} className="bg-white border-2 border-slate-200 p-6 rounded-2xl hover:border-emerald-300 hover:shadow-lg transition-all">
                                            <div className="flex justify-between items-start mb-4">
                                                <div className="flex-1">
                                                    <div className="flex items-center gap-3 mb-2">
                                                        <span className="text-slate-400 font-bold text-sm">#{idx + 1}</span>
                                                        <h4 className="font-bold text-lg text-slate-800">{module.module_name}</h4>
                                                    </div>
                                                </div>
                                                <div className="flex gap-2">
                                                    <span className={`text-xs px-3 py-1.5 rounded-full font-bold ${module.confidence === 'high'
                                                        ? 'bg-emerald-100 text-emerald-700 border border-emerald-200'
                                                        : module.confidence === 'medium'
                                                            ? 'bg-blue-100 text-blue-700 border border-blue-200'
                                                            : 'bg-amber-100 text-amber-700 border border-amber-200'
                                                        }`}>
                                                        {module.confidence.toUpperCase()}
                                                    </span>
                                                    <span className="text-xs px-3 py-1.5 rounded-full font-bold bg-slate-100 text-slate-700 border border-slate-200">
                                                        Score: {module.match_score}
                                                    </span>
                                                </div>
                                            </div>

                                            <p className="text-sm text-slate-600 mb-4 leading-relaxed">{module.description}</p>

                                            <div className="bg-linear-to-r from-slate-50 to-blue-50 p-4 rounded-xl mb-4 border border-slate-200">
                                                <p className="text-xs font-bold text-slate-500 mb-2 uppercase tracking-wide">Justification</p>
                                                <p className="text-sm text-slate-700 leading-relaxed">{module.justification}</p>
                                            </div>

                                            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                                {module.signature_matches.length > 0 && (
                                                    <div className="bg-emerald-50 p-3 rounded-lg border border-emerald-100">
                                                        <p className="text-xs font-bold text-emerald-700 mb-2 uppercase tracking-wide">
                                                            🎯 Signature Matches ({module.signature_matches.length})
                                                        </p>
                                                        <div className="flex flex-wrap gap-1">
                                                            {module.signature_matches.slice(0, 5).map((sig, i) => (
                                                                <span key={i} className="text-xs px-2 py-1 bg-emerald-200 text-emerald-800 rounded font-medium">
                                                                    {sig}
                                                                </span>
                                                            ))}
                                                            {module.signature_matches.length > 5 && (
                                                                <span className="text-xs px-2 py-1 bg-emerald-100 text-emerald-700 rounded">
                                                                    +{module.signature_matches.length - 5} more
                                                                </span>
                                                            )}
                                                        </div>
                                                    </div>
                                                )}

                                                {module.keyword_matches.length > 0 && (
                                                    <div className="bg-blue-50 p-3 rounded-lg border border-blue-100">
                                                        <p className="text-xs font-bold text-blue-700 mb-2 uppercase tracking-wide">
                                                            🔑 Keyword Matches ({module.total_keyword_matches})
                                                        </p>
                                                        <div className="flex flex-wrap gap-1">
                                                            {module.keyword_matches.slice(0, 8).map((kw, i) => (
                                                                <span key={i} className="text-xs px-2 py-1 bg-blue-200 text-blue-800 rounded font-medium">
                                                                    {kw}
                                                                </span>
                                                            ))}
                                                            {module.keyword_matches.length > 8 && (
                                                                <span className="text-xs px-2 py-1 bg-blue-100 text-blue-700 rounded">
                                                                    +{module.keyword_matches.length - 8} more
                                                                </span>
                                                            )}
                                                        </div>
                                                    </div>
                                                )}
                                            </div>
                                        </div>
                                    ))}
                                </div>

                                <div className="flex gap-4">
                                    <button
                                        onClick={handleDownloadModules}
                                        className="flex-1 py-3 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl font-bold transition-all shadow-lg active:scale-95 flex justify-center items-center gap-2"
                                    >
                                        <Upload className="rotate-180" size={20} />
                                        Download as Excel
                                    </button>
                                    <button
                                        onClick={() => setCurrentStep("scope")}
                                        className="flex-1 py-3 bg-amber-600 hover:bg-amber-700 text-white rounded-xl font-bold transition-all shadow-lg active:scale-95 flex justify-center items-center gap-2"
                                    >
                                        Go to Scope Summary
                                        <ChevronRight size={20} />
                                    </button>
                                </div>
                            </div>
                        )}
                    </div>
                )}

                {/* Scope Summary Step */}
                {currentStep === "scope" && (
                    <div className="bg-white border border-slate-200 shadow-xl rounded-3xl p-8">
                        <div className="flex items-center gap-4 mb-6">
                            <div className="p-3 bg-amber-50 rounded-xl">
                                <FileText className="text-amber-600" size={28} />
                            </div>
                            <div>
                                <h2 className="text-2xl font-bold text-slate-800">Step 7: Scope Summary</h2>
                                <p className="text-slate-500">Generate project scope based on Document Type and extracted details</p>
                            </div>
                        </div>

                        {!scopeSummary ? (
                            <button
                                onClick={handleGenerateScope}
                                disabled={loading}
                                className="w-full py-3 bg-amber-600 hover:bg-amber-700 disabled:opacity-50 text-white rounded-xl font-bold transition-all shadow-lg active:scale-95 flex justify-center items-center gap-2"
                            >
                                {loading ? <Loader2 className="animate-spin" size={20} /> : <FileText size={20} />}
                                Generate Scope Summary
                            </button>
                        ) : (
                            <div className="space-y-6">
                                <div className="bg-amber-50 border border-amber-200 p-6 rounded-2xl">
                                    <h3 className="text-xl font-bold text-amber-900 mb-4">{scopeSummary.title}</h3>
                                    <div className="bg-white/50 p-4 rounded-xl text-sm text-slate-700 whitespace-pre-wrap max-h-96 overflow-y-auto font-mono">
                                        {scopeSummary.content}
                                    </div>
                                </div>
                                <button
                                    onClick={() => setCurrentStep("complete")}
                                    className="w-full py-3 bg-linear-to-r from-emerald-600 to-teal-600 hover:from-emerald-700 hover:to-teal-700 text-white rounded-xl font-bold transition-all shadow-lg active:scale-95 flex justify-center items-center gap-2"
                                >
                                    <CheckCircle size={20} />
                                    Complete Process
                                </button>
                            </div>
                        )}
                    </div>
                )}

                {/* Executive Summary Step */}
                {/* Complete Step */}
                {currentStep === "complete" && (
                    <div className="bg-linear-to-br from-emerald-50 to-teal-50 border-2 border-emerald-300 shadow-2xl rounded-3xl p-8">
                        <div className="text-center mb-8">
                            <div className="inline-flex p-4 bg-emerald-100 rounded-full mb-4">
                                <CheckCircle className="text-emerald-600" size={48} />
                            </div>
                            <h2 className="text-3xl font-bold text-slate-800 mb-2">Process Complete!</h2>
                            <p className="text-slate-600">All steps have been successfully executed</p>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
                            <div className="bg-white p-6 rounded-2xl shadow-sm">
                                <p className="text-sm text-slate-500 mb-1">Document Type</p>
                                <p className="text-xl font-bold text-blue-600 capitalize">
                                    {classification?.type.replace('_', ' ')}
                                </p>
                            </div>
                            <div className="bg-white p-6 rounded-2xl shadow-sm">
                                <p className="text-sm text-slate-500 mb-1">Modules Found/Analyzed</p>
                                <p className="text-xl font-bold text-purple-600">
                                    {existingModules?.total_modules_found || requirementsAnalysis?.total_use_cases || 0}
                                </p>
                            </div>
                            <div className="bg-white p-6 rounded-2xl shadow-sm">
                                <p className="text-sm text-slate-500 mb-1">Modules Allocated</p>
                                <p className="text-xl font-bold text-emerald-600">
                                    {allocatedModules.length}
                                </p>
                            </div>
                        </div>

                        {scopeSummary && (
                            <div className="bg-white border border-slate-200 p-6 rounded-2xl mb-4 shadow-sm">
                                <div className="flex justify-between items-center mb-4">
                                    <h3 className="font-bold text-lg text-slate-800">{scopeSummary.title}</h3>
                                    <div className="flex gap-2">
                                        <button
                                            onClick={() => handleDownloadScope("docx")}
                                            className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg text-sm font-bold transition-all"
                                        >
                                            <FileText size={16} />
                                            DOCX
                                        </button>
                                        <button
                                            onClick={() => handleDownloadScope("pdf")}
                                            className="flex items-center gap-2 bg-rose-600 hover:bg-rose-700 text-white px-4 py-2 rounded-lg text-sm font-bold transition-all"
                                        >
                                            <FileText size={16} />
                                            PDF
                                        </button>
                                    </div>
                                </div>
                                <div className="text-sm text-slate-600 line-clamp-3 italic bg-slate-50 p-3 rounded-lg border border-slate-100">
                                    {scopeSummary.content.substring(0, 300)}...
                                </div>
                            </div>
                        )}

                        {/* Link to Executive Summary Generator */}
                        <div className="bg-linear-to-r from-purple-50 to-indigo-50 border border-purple-200 p-6 rounded-2xl mb-8">
                            <div className="flex items-center justify-between">
                                <div>
                                    <h3 className="font-bold text-lg text-purple-800 mb-1">Need an Executive Summary?</h3>
                                    <p className="text-sm text-purple-600">Generate a professional AI-powered executive summary for your proposal</p>
                                </div>
                                <button
                                    onClick={() => window.location.href = '/executive-summary'}
                                    className="flex items-center gap-2 bg-linear-to-r from-purple-600 to-indigo-600 hover:from-purple-700 hover:to-indigo-700 text-white px-6 py-3 rounded-xl font-bold transition-all shadow-lg"
                                >
                                    <Sparkles size={20} />
                                    Go to Executive Summary
                                </button>
                            </div>
                        </div>

                        <div className="flex gap-4">
                            <button
                                onClick={handleDownloadModules}
                                disabled={allocatedModules.length === 0}
                                className="flex-1 py-3 bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 disabled:cursor-not-allowed text-white rounded-xl font-bold transition-all shadow-lg active:scale-95 flex justify-center items-center gap-2"
                            >
                                <Upload className="rotate-180" size={20} />
                                Download Modules
                            </button>
                            <button
                                onClick={() => {
                                    setCurrentStep("upload");
                                    setFile(null);
                                    setClassification(null);
                                    setExistingModules(null);
                                    setRequirementsAnalysis(null);
                                    setAllocatedModules([]);
                                    setScopeSummary(null);
                                    setStatus(null);
                                }}
                                className="flex-1 py-3 bg-slate-600 hover:bg-slate-700 text-white rounded-xl font-bold transition-all shadow-lg active:scale-95"
                            >
                                Start New Process
                            </button>
                            <button
                                onClick={() => window.location.href = '/'}
                                className="flex-1 py-3 bg-blue-600 hover:bg-blue-700 text-white rounded-xl font-bold transition-all shadow-lg active:scale-95"
                            >
                                Back to Home
                            </button>
                        </div>
                    </div>
                )}
            </main>

            {/* Status Messages */}
            {status && (
                <div className={`mt-8 p-4 rounded-2xl flex items-center gap-3 w-full max-w-6xl border shadow-lg animate-in fade-in slide-in-from-bottom-4 ${status.type === "success"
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
