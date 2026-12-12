import React, { useEffect, useState } from "react";
import { AlertOctagon } from "lucide-react";
import Header from "./components/Header";
import LogInputPanel from "./components/LogInputPanel";
import PreprocessingPreview from "./components/PreprocessingPreview";
import AnalysisStatusBar from "./components/AnalysisStatusBar";
import IncidentOverview from "./components/IncidentOverview";
import AnalysisMetricsCharts from "./components/AnalysisMetricsCharts";
import IncidentTimeline from "./components/IncidentTimeline";
import HypothesesPanel from "./components/HypothesesPanel";
import DebuggingChecklist from "./components/DebuggingChecklist";
import ErrorPatternExplorer from "./components/ErrorPatternExplorer";
import HistoryDrawer from "./components/HistoryDrawer";
import {
  analyzeIncident,
  analyzeUploadedFile,
  deleteHistoryItem,
  fetchHealth,
  fetchHistory,
  fetchHistoryDetail,
  fetchRecurringPatterns,
  fetchSampleDetail,
  fetchSamples,
  preprocessLogs,
  preprocessUploadedFile,
} from "./services/api";

const DEFAULT_CONFIG = {
  service_name: "checkout-api",
  environment: "Production",
  time_window: "all",
  top_n: 10,
  severity_filter: "",
  analysis_mode: "auto",
};

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export default function App() {
  const [theme, setTheme] = useState("dark");
  const [health, setHealth] = useState(null);
  const [samples, setSamples] = useState([]);
  const [selectedSampleId, setSelectedSampleId] = useState("");
  const [rawLogs, setRawLogs] = useState("");
  const [uploadedFile, setUploadedFile] = useState(null);
  const [config, setConfig] = useState(DEFAULT_CONFIG);

  const [preprocessing, setPreprocessing] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [isRunning, setIsRunning] = useState(false);
  const [currentStage, setCurrentStage] = useState("");
  const [errorMsg, setErrorMsg] = useState("");

  const [completedStepsMap, setCompletedStepsMap] = useState({});
  const [historyOpen, setHistoryOpen] = useState(false);
  const [historyItems, setHistoryItems] = useState([]);
  const [recurringPatterns, setRecurringPatterns] = useState([]);
  const [comparisonData, setComparisonData] = useState([]);

  useEffect(() => {
    document.documentElement.className = theme;
  }, [theme]);

  const loadInitialData = async () => {
    try {
      const [h, s] = await Promise.all([fetchHealth(), fetchSamples()]);
      setHealth(h);
      setSamples(s);
    } catch {
      setHealth({ status: "offline" });
    }
    refreshHistory();
  };

  const refreshHistory = async () => {
    try {
      const [items, patterns] = await Promise.all([
        fetchHistory(),
        fetchRecurringPatterns(),
      ]);
      setHistoryItems(items);
      setRecurringPatterns(patterns);
    } catch {
      // Ignore if backend is starting up
    }
  };

  useEffect(() => {
    loadInitialData();
  }, []);

  const handleSelectSample = async (sampleId) => {
    setSelectedSampleId(sampleId);
    setErrorMsg("");
    if (!sampleId) return;

    try {
      const detail = await fetchSampleDetail(sampleId);
      setUploadedFile(null);
      setRawLogs(detail.raw_logs);
      setConfig((prev) => ({
        ...prev,
        service_name: detail.service_name,
        environment: detail.environment,
      }));
      setPreprocessing(null);
      setAnalysis(null);
      setCurrentStage("");
    } catch (err) {
      setErrorMsg(`Failed to load sample dataset: ${err.message}`);
    }
  };

  const handleSelectFile = (file) => {
    setErrorMsg("");
    setSelectedSampleId("");
    setUploadedFile(file);
    setPreprocessing(null);
    setAnalysis(null);

    // Read file text for preview in textarea when reasonably sized
    if (file.size <= 512 * 1024) {
      const reader = new FileReader();
      reader.onload = (e) => {
        if (typeof e.target?.result === "string") {
          setRawLogs(e.target.result);
        }
      };
      reader.readAsText(file);
    } else {
      setRawLogs("");
    }
  };

  const handleRemoveFile = () => {
    setUploadedFile(null);
    setRawLogs("");
    setPreprocessing(null);
  };

  const handlePreprocess = async () => {
    setErrorMsg("");
    setIsRunning(true);
    setCurrentStage("reading");

    try {
      await sleep(120);
      setCurrentStage("preprocessing");
      let result;
      if (uploadedFile) {
        result = await preprocessUploadedFile(uploadedFile, config);
      } else {
        result = await preprocessLogs({
          raw_logs: rawLogs,
          service_name: config.service_name,
          environment: config.environment,
          time_window: config.time_window,
          top_n: config.top_n,
          severity_filter: config.severity_filter || null,
          analysis_mode: config.analysis_mode,
        });
      }
      setCurrentStage("grouping");
      await sleep(120);
      setPreprocessing(result);
      setCurrentStage("");
    } catch (err) {
      setErrorMsg(err.message || "Preprocessing failed.");
      setCurrentStage("");
    } finally {
      setIsRunning(false);
    }
  };

  const handleAnalyze = async () => {
    setErrorMsg("");
    setIsRunning(true);
    setAnalysis(null);

    try {
      setCurrentStage("reading");
      await sleep(140);
      setCurrentStage("preprocessing");
      await sleep(140);
      setCurrentStage("grouping");
      await sleep(140);
      setCurrentStage("summarizing");
      await sleep(120);
      setCurrentStage("analyzing");

      let result;
      if (uploadedFile) {
        result = await analyzeUploadedFile(uploadedFile, config);
      } else {
        result = await analyzeIncident({
          raw_logs: rawLogs,
          service_name: config.service_name,
          environment: config.environment,
          time_window: config.time_window,
          top_n: config.top_n,
          severity_filter: config.severity_filter || null,
          analysis_mode: config.analysis_mode,
          save_history: true,
        });
      }

      setCurrentStage("rendering");
      await sleep(120);
      setPreprocessing(result.preprocessing);
      setAnalysis(result);
      refreshHistory();
    } catch (err) {
      setErrorMsg(err.message || "Incident analysis failed.");
      setCurrentStage("");
    } finally {
      setIsRunning(false);
    }
  };

  const handleReset = () => {
    setSelectedSampleId("");
    setRawLogs("");
    setUploadedFile(null);
    setConfig(DEFAULT_CONFIG);
    setPreprocessing(null);
    setAnalysis(null);
    setCurrentStage("");
    setErrorMsg("");
  };

  const handleToggleStep = (stepIdx) => {
    if (!analysis) return;
    const id = analysis.incident_id;
    setCompletedStepsMap((prev) => {
      const current = prev[id] || [];
      const next = current.includes(stepIdx)
        ? current.filter((i) => i !== stepIdx)
        : [...current, stepIdx];
      return { ...prev, [id]: next };
    });
  };

  const handleLoadHistoryIncident = async (incidentId) => {
    try {
      const detail = await fetchHistoryDetail(incidentId);
      setAnalysis(detail);
      setPreprocessing(detail.preprocessing);
      setCurrentStage("rendering");
      setHistoryOpen(false);
      setErrorMsg("");
    } catch (err) {
      setErrorMsg(`Failed to load stored incident: ${err.message}`);
    }
  };

  const handleDeleteHistoryIncident = async (incidentId) => {
    try {
      await deleteHistoryItem(incidentId);
      refreshHistory();
    } catch (err) {
      setErrorMsg(`Failed to delete history item: ${err.message}`);
    }
  };

  const handleCompareIncidents = async (id1, id2) => {
    try {
      const [d1, d2] = await Promise.all([fetchHistoryDetail(id1), fetchHistoryDetail(id2)]);
      setComparisonData([d1, d2]);
    } catch (err) {
      setErrorMsg(`Failed to compare incidents: ${err.message}`);
    }
  };

  return (
    <div className="min-h-screen bg-[#0b1120] text-slate-100">
      <Header
        health={health}
        analysisMode={config.analysis_mode}
        onOpenHistory={() => {
          refreshHistory();
          setHistoryOpen(true);
        }}
        historyCount={historyItems.length}
        onReset={handleReset}
        theme={theme}
        onToggleTheme={() => setTheme((prev) => (prev === "dark" ? "light" : "dark"))}
      />

      <main className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6">
        {errorMsg && (
          <div className="no-print flex items-start gap-3 rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
            <AlertOctagon className="mt-0.5 h-5 w-5 shrink-0 text-rose-400" />
            <div>
              <div className="font-semibold text-rose-300">Analysis Error</div>
              <p className="mt-0.5 text-xs">{errorMsg}</p>
            </div>
          </div>
        )}

        <LogInputPanel
          rawLogs={rawLogs}
          onChangeRawLogs={(val) => {
            setRawLogs(val);
            if (uploadedFile) setUploadedFile(null);
          }}
          uploadedFile={uploadedFile}
          onSelectFile={handleSelectFile}
          onRemoveFile={handleRemoveFile}
          config={config}
          onChangeConfig={setConfig}
          samples={samples}
          selectedSampleId={selectedSampleId}
          onSelectSample={handleSelectSample}
          onPreprocess={handlePreprocess}
          onAnalyze={handleAnalyze}
          isRunning={isRunning}
        />

        <AnalysisStatusBar currentStage={currentStage} isRunning={isRunning} />

        <PreprocessingPreview preprocessing={preprocessing} />

        {analysis && (
          <div className="space-y-6">
            <IncidentOverview analysis={analysis} />
            <AnalysisMetricsCharts analysis={analysis} />
            <HypothesesPanel
              hypotheses={analysis.root_cause_hypotheses}
              isAiGenerated={analysis.is_ai_generated}
            />
            <IncidentTimeline timeline={analysis.timeline} />
            <DebuggingChecklist
              steps={analysis.next_debugging_steps}
              completedIndices={completedStepsMap[analysis.incident_id] || []}
              onToggleStep={handleToggleStep}
            />
            <ErrorPatternExplorer patterns={analysis.preprocessing?.all_patterns} />
          </div>
        )}
      </main>

      <HistoryDrawer
        isOpen={historyOpen}
        onClose={() => setHistoryOpen(false)}
        historyItems={historyItems}
        recurringPatterns={recurringPatterns}
        onLoadIncident={handleLoadHistoryIncident}
        onDeleteIncident={handleDeleteHistoryIncident}
        onCompareIncidents={handleCompareIncidents}
        comparisonData={comparisonData}
      />
    </div>
  );
}
