'use client';

import { useState, useEffect } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

interface OperationMetrics {
  operation: string;
  count: number;
  success_rate: number;
  avg_duration: number;
  min_duration: number;
  max_duration: number;
  total_duration: number;
}

export default function MetricsDashboard() {
  const [metrics, setMetrics] = useState<Record<string, OperationMetrics>>({});
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    fetchMetrics();
  }, []);

  const fetchMetrics = async () => {
    try {
      const response = await fetch(`${API_BASE}/api/metrics/operations`);
      if (response.ok) {
        const data = await response.json();
        setMetrics(data);
      }
    } catch (error) {
      console.error('Error fetching metrics:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const formatDuration = (seconds: number) => {
    if (seconds < 1) return `${(seconds * 1000).toFixed(0)}ms`;
    return `${seconds.toFixed(1)}s`;
  };

  const formatSuccessRate = (rate: number) => {
    return `${rate.toFixed(1)}%`;
  };

  if (isLoading) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>📊 Performance Metrics</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-gray-500">Loading metrics...</p>
        </CardContent>
      </Card>
    );
  }

  const operationIcons: Record<string, string> = {
    resume_upload: '📄',
    pdf_parse: '🔍',
    resume_save: '💾',
    job_scrape: '🌐',
    resume_suggestions: '🤖',
    create_tailored_resume: '📑'
  };

  const operationNames: Record<string, string> = {
    resume_upload: 'Resume Upload',
    pdf_parse: 'PDF Parsing',
    resume_save: 'Resume Save',
    job_scrape: 'Job Scraping',
    resume_suggestions: 'AI Suggestions',
    create_tailored_resume: 'Resume Tailoring'
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          📊 Performance Metrics
          <span className="text-xs text-gray-500">(Last 30 days)</span>
        </CardTitle>
      </CardHeader>
      <CardContent>
        {Object.keys(metrics).length === 0 ? (
          <p className="text-sm text-gray-500">No metrics available yet. Upload a resume or use the application tracker to generate metrics.</p>
        ) : (
          <div className="space-y-4">
            {Object.entries(metrics).map(([operation, data]) => (
              <div key={operation} className="border rounded-lg p-4">
                <div className="flex items-center justify-between mb-2">
                  <h4 className="font-medium flex items-center gap-2">
                    <span>{operationIcons[operation] || '⚡'}</span>
                    {operationNames[operation] || operation}
                  </h4>
                  <div className="flex items-center gap-4 text-sm text-gray-600">
                    <span>✅ {formatSuccessRate(data.success_rate)}</span>
                    <span>📊 {data.count} ops</span>
                  </div>
                </div>
                
                <div className="grid grid-cols-3 gap-4 text-sm">
                  <div>
                    <p className="text-gray-500">Average</p>
                    <p className="font-medium">{formatDuration(data.avg_duration)}</p>
                  </div>
                  <div>
                    <p className="text-gray-500">Fastest</p>
                    <p className="font-medium text-green-600">{formatDuration(data.min_duration)}</p>
                  </div>
                  <div>
                    <p className="text-gray-500">Slowest</p>
                    <p className="font-medium text-red-600">{formatDuration(data.max_duration)}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
        
        <div className="mt-4 pt-4 border-t">
          <button 
            onClick={fetchMetrics}
            className="text-sm text-blue-600 hover:text-blue-800"
          >
            🔄 Refresh Metrics
          </button>
        </div>
      </CardContent>
    </Card>
  );
}