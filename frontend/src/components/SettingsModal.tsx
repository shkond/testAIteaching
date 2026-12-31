import { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import type { ConnectionStatus, PublicSettings, StepResult } from '../types';

interface SettingsModalProps {
  open: boolean;
  settings: PublicSettings | null;
  onClose: () => void;
  onSaved: (state: StepResult | null, connection?: ConnectionStatus) => void;
}

export function SettingsModal({
  open,
  settings,
  onClose,
  onSaved,
}: SettingsModalProps) {
  const [mcMode, setMcMode] = useState<'simulator' | 'papermc'>('simulator');
  const [mcUrl, setMcUrl] = useState('ws://127.0.0.1:8765');
  const [llmUrl, setLlmUrl] = useState('http://127.0.0.1:11434/v1');
  const [llmModel, setLlmModel] = useState('qwen2.5:7b');
  const [llmKey, setLlmKey] = useState('ollama');

  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [mcTestResult, setMcTestResult] = useState<{ ok: boolean; msg: string } | null>(null);
  const [llmTestResult, setLlmTestResult] = useState<{ ok: boolean; msg: string } | null>(null);

  useEffect(() => {
    if (open && settings) {
      setMcMode(settings.minecraft_mode);
      setMcUrl(settings.minecraft_ws_url);
      setLlmUrl(settings.llm_base_url);
      setLlmModel(settings.llm_model);
      setMcTestResult(null);
      setLlmTestResult(null);
    }
  }, [open, settings]);

  if (!open) return null;

  const handleSave = async () => {
    setSaving(true);
    setMcTestResult(null);
    try {
      const [mcRes, llmRes] = await Promise.all([
        fetch('/api/settings/minecraft', {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            minecraft_mode: mcMode,
            minecraft_ws_url: mcUrl,
            minecraft_timeout_sec: 5.0,
          }),
        }),
        fetch('/api/settings/llm', {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            llm_base_url: llmUrl,
            llm_api_key: llmKey,
            llm_model: llmModel,
            llm_timeout_sec: 30.0,
          }),
        }),
      ]);
      const mcData = await mcRes.json();
      await llmRes.json();
      if (mcData.ok) {
        setMcTestResult({ ok: true, msg: '設定を保存し、接続を確認しました。' });
      } else {
        setMcTestResult({
          ok: false,
          msg: `設定は保存しましたが接続できませんでした: ${mcData.error ?? '不明なエラー'}`,
        });
      }
      onSaved(mcData.state ?? null, mcData.connection);
    } catch (err) {
      setMcTestResult({ ok: false, msg: `保存に失敗しました: ${String(err)}` });
    } finally {
      setSaving(false);
    }
  };

  const handleTestLlm = async () => {
    setTesting(true);
    setLlmTestResult(null);
    try {
      await fetch('/api/settings/llm', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          llm_base_url: llmUrl,
          llm_api_key: llmKey,
          llm_model: llmModel,
          llm_timeout_sec: 30.0,
        }),
      });
      const res = await fetch('/api/settings/llm/test', { method: 'POST' });
      const data = await res.json();
      setLlmTestResult({
        ok: Boolean(data.ok),
        msg:
          data.message +
          (Array.isArray(data.models) && data.models.length > 0
            ? ` (検出モデル: ${data.models.slice(0, 4).join(', ')})`
            : ''),
      });
    } catch (err) {
      setLlmTestResult({ ok: false, msg: `接続テスト失敗: ${String(err)}` });
    } finally {
      setTesting(false);
    }
  };

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="settings-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="modal-card">
        <div className="modal-header">
          <h2 id="settings-title">接続設定（PaperMC &amp; ローカルLLM）</h2>
          <button type="button" className="btn btn-ghost" onClick={onClose} aria-label="閉じる">
            <X size={16} />
          </button>
        </div>

        <div className="modal-body">
          <div className="settings-group">
            <h3>Minecraft 接続先</h3>
            <div className="radio-row">
              <label className={`radio-option ${mcMode === 'simulator' ? 'selected' : ''}`}>
                <input
                  type="radio"
                  name="mcMode"
                  checked={mcMode === 'simulator'}
                  onChange={() => setMcMode('simulator')}
                />
                内蔵シミュレーター
              </label>
              <label className={`radio-option ${mcMode === 'papermc' ? 'selected' : ''}`}>
                <input
                  type="radio"
                  name="mcMode"
                  checked={mcMode === 'papermc'}
                  onChange={() => setMcMode('papermc')}
                />
                PaperMC (WebSocket)
              </label>
            </div>
            <label className="field-label">
              PaperMC WebSocket URL
              <input
                type="text"
                className="field-input"
                value={mcUrl}
                onChange={(e) => setMcUrl(e.target.value)}
                placeholder="ws://127.0.0.1:8765"
              />
            </label>
            {mcTestResult && (
              <div className={`test-result ${mcTestResult.ok ? 'ok' : 'err'}`}>
                {mcTestResult.msg}
              </div>
            )}
          </div>

          <div className="settings-group">
            <h3>ローカルLLM（OpenAI互換 REST API）</h3>
            <label className="field-label">
              Base URL（例: Ollama http://127.0.0.1:11434/v1）
              <input
                type="text"
                className="field-input"
                value={llmUrl}
                onChange={(e) => setLlmUrl(e.target.value)}
              />
            </label>
            <label className="field-label">
              モデル名
              <input
                type="text"
                className="field-input"
                value={llmModel}
                onChange={(e) => setLlmModel(e.target.value)}
              />
            </label>
            <label className="field-label">
              API Key（Ollama等では任意の文字列で可）
              <input
                type="password"
                className="field-input"
                value={llmKey}
                onChange={(e) => setLlmKey(e.target.value)}
              />
            </label>
            <div>
              <button
                id="btn-test-llm"
                type="button"
                className="btn btn-secondary"
                onClick={handleTestLlm}
                disabled={testing}
              >
                {testing ? '確認中...' : 'LLM 接続テスト'}
              </button>
            </div>
            {llmTestResult && (
              <div className={`test-result ${llmTestResult.ok ? 'ok' : 'err'}`}>
                {llmTestResult.msg}
              </div>
            )}
          </div>
        </div>

        <div className="modal-footer">
          <button type="button" className="btn btn-secondary" onClick={onClose}>
            閉じる
          </button>
          <button
            id="btn-save-settings"
            type="button"
            className="btn btn-primary"
            onClick={handleSave}
            disabled={saving}
          >
            {saving ? '保存中...' : '保存して適用'}
          </button>
        </div>
      </div>
    </div>
  );
}
