'use client';

import { useState, useEffect } from 'react';
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

interface Application {
  application_id: string;
  company_name: string;
  job_title: string;
  job_url?: string;
  status: string;
  applied_date?: string;
  deadline?: string;
  priority: string;
  tags: string[];
  company_research: Record<string, any>;
  company_notes?: string;
  suggested_resume_edits?: any;
  outreach_count: number;
  created_at: string;
  updated_at: string;
}

interface OutreachContact {
  contact_id: string;
  name: string;
  role?: string;
  email?: string;
  linkedin_url?: string;
  outreach_date?: string;
  outreach_method: string;
  outreach_status: string;
  message_subject?: string;
  message_content?: string;
  response_content?: string;
  relationship_context?: string;
  notes?: string;
  follow_up_date?: string;
  follow_up_count: number;
}

interface TimelineEvent {
  type: 'status_change' | 'outreach';
  date: string;
  // Status change fields
  old_status?: string;
  new_status?: string;
  notes?: string;
  // Outreach fields
  contact_name?: string;
  method?: string;
  status?: string;
}

function TimelineView({ applicationId }: { applicationId: string }) {
  const [events, setEvents] = useState<TimelineEvent[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchTimeline = async () => {
      try {
        setLoading(true);
        const response = await fetch(`${API_BASE}/api/applications/${applicationId}/timeline`);
        if (response.ok) {
          const data = await response.json();
          setEvents(data);
        }
      } catch (error) {
        console.error('Error fetching timeline:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchTimeline();
  }, [applicationId]);

  if (loading) {
    return <div className="text-center py-8 text-gray-500">Loading timeline...</div>;
  }

  if (events.length === 0) {
    return (
      <div className="text-center py-8 text-gray-500">
        <p className="text-sm">No activity recorded yet.</p>
      </div>
    );
  }

  return (
    <div className="border-l-2 border-gray-200 ml-3 space-y-6 pl-6 py-2 relative">
      {events.map((event, i) => (
        <div key={i} className="relative">
          {/* Dot on the timeline */}
          <div className={`absolute -left-[31px] top-1 w-4 h-4 rounded-full border-2 border-white shadow-sm ${event.type === 'status_change' ? 'bg-blue-500' : 'bg-purple-500'
            }`} />

          <div className="flex flex-col">
            <span className="text-xs text-gray-400 mb-1">
              {new Date(event.date).toISOString().split('T')[0]} {new Date(event.date).toISOString().split('T')[1].split('.')[0]}
            </span>

            {event.type === 'status_change' ? (
              <div className="bg-gray-50 p-3 rounded-lg border">
                <p className="text-sm font-medium text-gray-800">
                  Status changed to <span className="text-blue-600">{event.new_status?.replace('_', ' ')}</span>
                </p>
                {event.old_status && (
                  <p className="text-xs text-gray-500 mt-1">
                    Previous: {event.old_status.replace('_', ' ')}
                  </p>
                )}
                {event.notes && (
                  <p className="text-xs text-gray-600 mt-2 italic">
                    "{event.notes}"
                  </p>
                )}
              </div>
            ) : (
              <div className="bg-purple-50 p-3 rounded-lg border border-purple-100">
                <p className="text-sm font-medium text-purple-900">
                  Outreach to {event.contact_name}
                </p>
                <div className="flex gap-2 mt-1">
                  <Badge variant="outline" className="text-xs bg-white text-purple-700 hover:bg-white">
                    {event.method}
                  </Badge>
                  <Badge variant="outline" className="text-xs bg-white text-gray-600 hover:bg-white">
                    {event.status}
                  </Badge>
                </div>
              </div>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}

const statusColors = {
  researching: 'bg-blue-100 text-blue-800',
  applied: 'bg-green-100 text-green-800',
  phone_screen: 'bg-yellow-100 text-yellow-800',
  interview: 'bg-purple-100 text-purple-800',
  offer: 'bg-emerald-100 text-emerald-800',
  rejected: 'bg-red-100 text-red-800',
  withdrawn: 'bg-gray-100 text-gray-800'
};

const priorityColors = {
  high: 'bg-red-100 text-red-800',
  medium: 'bg-yellow-100 text-yellow-800',
  low: 'bg-green-100 text-green-800'
};

interface ApplicationTrackerProps {
  profileId?: string | null;
  onTransferToResumeCoach?: (suggestions: any, applicationContext: any) => void;
}

export default function ApplicationTracker({ profileId, onTransferToResumeCoach }: ApplicationTrackerProps) {
  const [applications, setApplications] = useState<Application[]>([]);
  const [selectedApp, setSelectedApp] = useState<Application | null>(null);
  const [outreachContacts, setOutreachContacts] = useState<OutreachContact[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [showNewApp, setShowNewApp] = useState(false);
  const [showOutreach, setShowOutreach] = useState(false);
  const [showResearch, setShowResearch] = useState(false);

  // New application form
  const [newApp, setNewApp] = useState({
    company_name: '',
    job_title: '',
    job_url: '',
    deadline: '',
    priority: 'medium',
    tags: ''
  });

  const [isScrapingUrl, setIsScrapingUrl] = useState(false);

  // Research form
  const [research, setResearch] = useState({
    size: '',
    stage: '',
    culture: '',
    tech_stack: '',
    requirements: '',
    notes: ''
  });

  // Outreach form
  const [newContact, setNewContact] = useState({
    name: '',
    role: '',
    email: '',
    linkedin_url: '',
    outreach_method: 'linkedin',
    message_subject: '',
    message_content: '',
    relationship_context: ''
  });

  useEffect(() => {
    fetchApplications();
  }, []);

  const fetchApplications = async () => {
    try {
      const response = await fetch(`${API_BASE}/api/applications`);
      if (response.ok) {
        const data = await response.json();
        setApplications(data);
      }
    } catch (error) {
      console.error('Error fetching applications:', error);
    }
  };

  const scrapeJobUrl = async () => {
    if (!newApp.job_url.trim()) return;

    setIsScrapingUrl(true);
    try {
      const response = await fetch(`${API_BASE}/api/jobs/scrape`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: newApp.job_url })
      });

      if (response.ok) {
        const scrapedData = await response.json();

        // Auto-fill form with scraped data
        setNewApp(prev => ({
          ...prev,
          company_name: scrapedData.company_name || prev.company_name,
          job_title: scrapedData.job_title || prev.job_title,
        }));

        // If we have tech stack or requirements, add them to research
        if (scrapedData.tech_stack || scrapedData.requirements) {
          setResearch(prev => ({
            ...prev,
            tech_stack: scrapedData.tech_stack ? scrapedData.tech_stack.join(', ') : prev.tech_stack,
            requirements: scrapedData.requirements ? scrapedData.requirements.join(', ') : prev.requirements,
            notes: scrapedData.description ? `Auto-scraped from ${scrapedData.source}:\n\n${scrapedData.description}` : prev.notes
          }));
        }
      }
    } catch (error) {
      console.error('Error scraping job URL:', error);
    } finally {
      setIsScrapingUrl(false);
    }
  };

  const createApplication = async () => {
    setIsLoading(true);
    try {
      const response = await fetch(`${API_BASE}/api/applications`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...newApp,
          tags: newApp.tags.split(',').map(t => t.trim()).filter(t => t)
        })
      });

      if (response.ok) {
        const app = await response.json();
        setApplications(prev => [app, ...prev]);

        // If we have scraped research data, save it
        if (research.tech_stack || research.requirements || research.notes) {
          const researchData = {
            tech_stack: research.tech_stack.split(',').map(t => t.trim()).filter(t => t),
            requirements: research.requirements.split(',').map(t => t.trim()).filter(t => t)
          };

          await fetch(`${API_BASE}/api/applications/${app.application_id}/research`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              research_data: researchData,
              notes: research.notes
            })
          });
        }

        setNewApp({
          company_name: '',
          job_title: '',
          job_url: '',
          deadline: '',
          priority: 'medium',
          tags: ''
        });
        setResearch({
          size: '',
          stage: '',
          culture: '',
          tech_stack: '',
          requirements: '',
          notes: ''
        });
        setShowNewApp(false);
      }
    } catch (error) {
      console.error('Error creating application:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const updateApplicationStatus = async (appId: string, status: string) => {
    try {
      const response = await fetch(`${API_BASE}/api/applications/${appId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status })
      });

      if (response.ok) {
        const updatedApp = await response.json();
        setApplications(prev => prev.map(app =>
          app.application_id === appId ? updatedApp : app
        ));
        if (selectedApp?.application_id === appId) {
          setSelectedApp(updatedApp);
        }
      }
    } catch (error) {
      console.error('Error updating status:', error);
    }
  };

  const updateResearch = async () => {
    if (!selectedApp) return;

    setIsLoading(true);
    try {
      const researchData = {
        size: research.size,
        stage: research.stage,
        culture: research.culture,
        tech_stack: research.tech_stack.split(',').map(t => t.trim()).filter(t => t),
        requirements: research.requirements.split(',').map(t => t.trim()).filter(t => t)
      };

      const response = await fetch(`${API_BASE}/api/applications/${selectedApp.application_id}/research`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          research_data: researchData,
          notes: research.notes
        })
      });

      if (response.ok) {
        // Refresh the application
        const appResponse = await fetch(`${API_BASE}/api/applications/${selectedApp.application_id}`);
        if (appResponse.ok) {
          const updatedApp = await appResponse.json();
          setSelectedApp(updatedApp);
          setApplications(prev => prev.map(app =>
            app.application_id === selectedApp.application_id ? updatedApp : app
          ));
        }
        setShowResearch(false);
      }
    } catch (error) {
      console.error('Error updating research:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const addOutreachContact = async () => {
    if (!selectedApp) return;

    setIsLoading(true);
    try {
      const response = await fetch(`${API_BASE}/api/applications/${selectedApp.application_id}/outreach`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(newContact)
      });

      if (response.ok) {
        fetchOutreachContacts(selectedApp.application_id);
        setNewContact({
          name: '',
          role: '',
          email: '',
          linkedin_url: '',
          outreach_method: 'linkedin',
          message_subject: '',
          message_content: '',
          relationship_context: ''
        });
        setShowOutreach(false);
      }
    } catch (error) {
      console.error('Error adding contact:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const fetchOutreachContacts = async (appId: string) => {
    try {
      const response = await fetch(`${API_BASE}/api/applications/${appId}/outreach`);
      if (response.ok) {
        const data = await response.json();
        setOutreachContacts(data);
      }
    } catch (error) {
      console.error('Error fetching contacts:', error);
    }
  };

  const generateResumeSuggestions = async () => {
    if (!selectedApp || !profileId) return;

    setIsLoading(true);
    try {
      const response = await fetch(`${API_BASE}/api/applications/${selectedApp.application_id}/resume-suggestions`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ profile_id: profileId })
      });

      if (response.ok) {
        const suggestions = await response.json();
        // Update the selected app with suggestions
        setSelectedApp(prev => prev ? { ...prev, suggested_resume_edits: suggestions } : null);
      }
    } catch (error) {
      console.error('Error generating suggestions:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const createTailoredResumeVersion = async () => {
    if (!selectedApp || !profileId) return;

    setIsLoading(true);
    try {
      const response = await fetch(`${API_BASE}/api/applications/${selectedApp.application_id}/create-resume-version`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          profile_id: profileId,
          apply_suggestions: true
        })
      });

      if (response.ok) {
        const result = await response.json();
        alert(`✅ Created tailored resume version: "${result.version_name}" (v${result.version_number})\n\nSkills emphasized: ${result.skills_emphasized.join(', ')}`);

        // Refresh the application to show the linked version
        const appResponse = await fetch(`${API_BASE}/api/applications/${selectedApp.application_id}`);
        if (appResponse.ok) {
          const updatedApp = await appResponse.json();
          setSelectedApp(updatedApp);
        }
      }
    } catch (error) {
      console.error('Error creating resume version:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const selectApplication = (app: Application) => {
    setSelectedApp(app);
    fetchOutreachContacts(app.application_id);
    // Load research data into form
    const research_data = app.company_research || {};
    setResearch({
      size: research_data.size || '',
      stage: research_data.stage || '',
      culture: research_data.culture || '',
      tech_stack: (research_data.tech_stack || []).join(', '),
      requirements: (research_data.requirements || []).join(', '),
      notes: app.company_notes || ''
    });
  };

  return (
    <div className="flex h-full gap-4">
      {/* Left: Applications List */}
      <Card className="w-1/3 flex flex-col">
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle className="flex items-center gap-2">
            <span className="text-xl">📋</span>
            Applications ({applications.length})
          </CardTitle>
          <Button onClick={() => setShowNewApp(true)} size="sm">
            + New
          </Button>
        </CardHeader>
        <CardContent className="flex-1 overflow-auto">
          <div className="space-y-3">
            {applications.map((app) => (
              <div
                key={app.application_id}
                onClick={() => selectApplication(app)}
                className={`p-3 border rounded-lg cursor-pointer transition-all hover:shadow-md ${selectedApp?.application_id === app.application_id
                  ? 'border-blue-500 bg-blue-50'
                  : 'border-gray-200 hover:border-gray-300'
                  }`}
              >
                <div className="flex items-start justify-between mb-2">
                  <div>
                    <h3 className="font-semibold text-sm">{app.company_name}</h3>
                    <p className="text-xs text-gray-600">{app.job_title}</p>
                  </div>
                  <div className="flex flex-col items-end gap-1">
                    <Badge className={`text-xs ${statusColors[app.status as keyof typeof statusColors]}`}>
                      {app.status.replace('_', ' ')}
                    </Badge>
                    <Badge className={`text-xs ${priorityColors[app.priority as keyof typeof priorityColors]}`}>
                      {app.priority}
                    </Badge>
                  </div>
                </div>

                <div className="flex items-center justify-between text-xs text-gray-500">
                  <span>👥 {app.outreach_count} contacts</span>
                  {app.deadline && (
                    <span>⏰ {new Date(app.deadline).toISOString().split('T')[0]}</span>
                  )}
                </div>

                {app.tags.length > 0 && (
                  <div className="flex flex-wrap gap-1 mt-2">
                    {app.tags.map((tag, i) => (
                      <span key={i} className="px-1.5 py-0.5 bg-gray-100 text-gray-600 text-xs rounded">
                        {tag}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Right: Application Details */}
      <Card className="flex-1 flex flex-col">
        {selectedApp ? (
          <>
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <span className="text-xl">🏢</span>
                  {selectedApp.company_name}
                </CardTitle>
                <p className="text-sm text-gray-600">{selectedApp.job_title}</p>
              </div>
              <div className="flex gap-2">
                <Select
                  value={selectedApp.status}
                  onValueChange={(status) => updateApplicationStatus(selectedApp.application_id, status)}
                >
                  <SelectTrigger className="w-32">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="researching">Researching</SelectItem>
                    <SelectItem value="applied">Applied</SelectItem>
                    <SelectItem value="phone_screen">Phone Screen</SelectItem>
                    <SelectItem value="interview">Interview</SelectItem>
                    <SelectItem value="offer">Offer</SelectItem>
                    <SelectItem value="rejected">Rejected</SelectItem>
                    <SelectItem value="withdrawn">Withdrawn</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </CardHeader>

            <CardContent className="flex-1 overflow-auto">
              <Tabs defaultValue="research" className="h-full">
                <TabsList className="grid w-full grid-cols-4">
                  <TabsTrigger value="research">🔍 Research</TabsTrigger>
                  <TabsTrigger value="outreach">👥 Outreach ({outreachContacts.length})</TabsTrigger>
                  <TabsTrigger value="resume">📄 Resume</TabsTrigger>
                  <TabsTrigger value="timeline">📅 Timeline</TabsTrigger>
                </TabsList>

                <TabsContent value="research" className="space-y-4">
                  <div className="flex justify-between items-center">
                    <h3 className="font-semibold">Company Research</h3>
                    <Button onClick={() => setShowResearch(true)} size="sm" variant="outline">
                      ✏️ Edit Research
                    </Button>
                  </div>

                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className="text-sm font-medium text-gray-700">Company Size</label>
                      <p className="text-sm text-gray-600">{selectedApp.company_research?.size || 'Not researched'}</p>
                    </div>
                    <div>
                      <label className="text-sm font-medium text-gray-700">Stage</label>
                      <p className="text-sm text-gray-600">{selectedApp.company_research?.stage || 'Not researched'}</p>
                    </div>
                    <div>
                      <label className="text-sm font-medium text-gray-700">Culture</label>
                      <p className="text-sm text-gray-600">{selectedApp.company_research?.culture || 'Not researched'}</p>
                    </div>
                    <div>
                      <label className="text-sm font-medium text-gray-700">Tech Stack</label>
                      <div className="flex flex-wrap gap-1 mt-1">
                        {(selectedApp.company_research?.tech_stack || []).map((tech: string, i: number) => (
                          <span key={i} className="px-2 py-1 bg-blue-100 text-blue-800 text-xs rounded">
                            {tech}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>

                  {selectedApp.company_notes && (
                    <div>
                      <label className="text-sm font-medium text-gray-700">Notes</label>
                      <div className="mt-1 p-3 bg-gray-50 rounded-lg">
                        <pre className="text-sm text-gray-600 whitespace-pre-wrap">{selectedApp.company_notes}</pre>
                      </div>
                    </div>
                  )}
                </TabsContent>

                <TabsContent value="outreach" className="space-y-4">
                  <div className="flex justify-between items-center">
                    <h3 className="font-semibold">Outreach Contacts</h3>
                    <Button onClick={() => setShowOutreach(true)} size="sm">
                      + Add Contact
                    </Button>
                  </div>

                  <div className="space-y-3">
                    {outreachContacts.map((contact) => (
                      <div key={contact.contact_id} className="p-3 border rounded-lg">
                        <div className="flex items-start justify-between mb-2">
                          <div>
                            <h4 className="font-medium text-sm">{contact.name}</h4>
                            {contact.role && <p className="text-xs text-gray-600">{contact.role}</p>}
                          </div>
                          <div className="flex flex-col items-end gap-1">
                            <Badge className={`text-xs ${contact.outreach_status === 'responded' ? 'bg-green-100 text-green-800' :
                              contact.outreach_status === 'sent' ? 'bg-blue-100 text-blue-800' :
                                'bg-gray-100 text-gray-800'
                              }`}>
                              {contact.outreach_status}
                            </Badge>
                            <span className="text-xs text-gray-500">{contact.outreach_method}</span>
                          </div>
                        </div>

                        {contact.outreach_date && (
                          <p className="text-xs text-gray-500 mb-2">
                            📅 Reached out: {new Date(contact.outreach_date).toISOString().split('T')[0]}
                          </p>
                        )}

                        {contact.message_subject && (
                          <div className="mb-2">
                            <p className="text-xs font-medium text-gray-700">Subject:</p>
                            <p className="text-xs text-gray-600">{contact.message_subject}</p>
                          </div>
                        )}

                        {contact.relationship_context && (
                          <div>
                            <p className="text-xs font-medium text-gray-700">Context:</p>
                            <p className="text-xs text-gray-600">{contact.relationship_context}</p>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </TabsContent>

                <TabsContent value="resume" className="space-y-4">
                  <div className="flex justify-between items-center">
                    <h3 className="font-semibold">Resume Customization</h3>
                    {profileId ? (
                      <div className="flex gap-2">
                        <Button
                          onClick={generateResumeSuggestions}
                          size="sm"
                          disabled={isLoading}
                          variant="outline"
                        >
                          {isLoading ? '⏳ Analyzing...' : '🤖 Get AI Suggestions'}
                        </Button>
                        {selectedApp?.suggested_resume_edits && (
                          <Button
                            onClick={createTailoredResumeVersion}
                            size="sm"
                            disabled={isLoading}
                          >
                            {isLoading ? '⏳ Creating...' : '📑 Create Tailored Version'}
                          </Button>
                        )}
                      </div>
                    ) : (
                      <div className="text-xs text-amber-600 bg-amber-50 px-3 py-1 rounded-full">
                        ⚠️ Resume required
                      </div>
                    )}
                  </div>

                  {!profileId ? (
                    <div className="text-center py-8 bg-amber-50 rounded-lg border border-amber-200">
                      <div className="text-amber-600 mb-2">📄</div>
                      <h4 className="font-medium text-amber-800 mb-2">Resume Required</h4>
                      <p className="text-sm text-amber-700 mb-4">
                        Upload your resume in the Resume Coach tab to get AI-powered customization suggestions for this application.
                      </p>
                      <div className="text-xs text-amber-600 space-y-1">
                        <p>• AI will analyze your resume against {selectedApp.company_name}'s requirements</p>
                        <p>• Get specific suggestions for skills to highlight</p>
                        <p>• Create tailored resume versions for different applications</p>
                      </div>
                    </div>
                  ) : selectedApp.suggested_resume_edits ? (
                    <div className="space-y-4">
                      <div className="p-4 bg-blue-50 rounded-lg">
                        <h4 className="font-medium text-sm mb-2">AI Analysis</h4>
                        <p className="text-sm text-gray-700">{selectedApp.suggested_resume_edits.analysis}</p>
                      </div>

                      {selectedApp.suggested_resume_edits.skills_to_highlight?.length > 0 && (
                        <div>
                          <h4 className="font-medium text-sm mb-2">Skills to Highlight</h4>
                          <div className="flex flex-wrap gap-2">
                            {selectedApp.suggested_resume_edits.skills_to_highlight.map((skill: string, i: number) => (
                              <span key={i} className="px-2 py-1 bg-green-100 text-green-800 text-xs rounded">
                                {skill}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {selectedApp.suggested_resume_edits.missing_skills?.length > 0 && (
                        <div>
                          <h4 className="font-medium text-sm mb-2">⚠️ Missing Skills</h4>
                          <div className="flex flex-wrap gap-2">
                            {selectedApp.suggested_resume_edits.missing_skills.map((skill: string, i: number) => (
                              <span key={i} className="px-2 py-1 bg-red-100 text-red-800 text-xs rounded">
                                {skill}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {selectedApp.suggested_resume_edits.suggestions?.length > 0 && (
                        <div>
                          <h4 className="font-medium text-sm mb-2">💡 Suggestions</h4>
                          <ul className="space-y-2">
                            {selectedApp.suggested_resume_edits.suggestions.map((suggestion: string, i: number) => (
                              <li key={i} className="text-sm text-gray-700 flex items-start gap-2">
                                <span className="text-blue-500">•</span>
                                {suggestion}
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {selectedApp.suggested_resume_edits.red_flags?.length > 0 && (
                        <div>
                          <h4 className="font-medium text-sm mb-2">🚩 Potential Concerns</h4>
                          <ul className="space-y-2">
                            {selectedApp.suggested_resume_edits.red_flags.map((flag: string, i: number) => (
                              <li key={i} className="text-sm text-red-700 flex items-start gap-2 bg-red-50 p-2 rounded">
                                <span className="text-red-500">⚠️</span>
                                {flag}
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {/* Transfer to Resume Coach Button */}
                      {onTransferToResumeCoach && (
                        <div className="pt-4 border-t">
                          <Button
                            onClick={() => onTransferToResumeCoach(
                              selectedApp.suggested_resume_edits,
                              {
                                company: selectedApp.company_name,
                                role: selectedApp.job_title,
                                applicationId: selectedApp.application_id
                              }
                            )}
                            className="w-full bg-purple-600 hover:bg-purple-700 text-white"
                            size="sm"
                          >
                            🎯 Review & Apply in Resume Coach
                          </Button>
                          <p className="text-xs text-gray-500 mt-2 text-center">
                            Switch to Resume Coach tab to interactively review and apply these suggestions
                          </p>
                        </div>
                      )}
                    </div>
                  ) : (
                    <div className="text-center py-8 text-gray-500">
                      <p className="text-sm">No resume analysis yet.</p>
                      <p className="text-xs mt-1">Click "Get AI Suggestions" to analyze fit with your research.</p>
                    </div>
                  )}
                </TabsContent>

                <TabsContent value="timeline" className="space-y-4">
                  <TimelineView applicationId={selectedApp.application_id} />
                </TabsContent>
              </Tabs>
            </CardContent>
          </>
        ) : (
          <CardContent className="flex-1 flex items-center justify-center">
            <div className="text-center text-gray-500">
              <span className="text-4xl mb-4 block">📋</span>
              <p>Select an application to view details</p>
              <p className="text-sm mt-1">or create a new one to get started</p>
            </div>
          </CardContent>
        )}
      </Card>

      {/* New Application Dialog */}
      <Dialog open={showNewApp} onOpenChange={setShowNewApp}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add New Application</DialogTitle>
          </DialogHeader>
          <div className="space-y-4">
            <div>
              <label className="text-sm font-medium">Company Name *</label>
              <Input
                value={newApp.company_name}
                onChange={(e) => setNewApp(prev => ({ ...prev, company_name: e.target.value }))}
                placeholder="e.g., Google"
              />
            </div>
            <div>
              <label className="text-sm font-medium">Job Title *</label>
              <Input
                value={newApp.job_title}
                onChange={(e) => setNewApp(prev => ({ ...prev, job_title: e.target.value }))}
                placeholder="e.g., Senior Software Engineer"
              />
            </div>
            <div>
              <label className="text-sm font-medium">Job URL</label>
              <div className="flex gap-2">
                <Input
                  value={newApp.job_url}
                  onChange={(e) => setNewApp(prev => ({ ...prev, job_url: e.target.value }))}
                  placeholder="https://jobs.company.com/position"
                  className="flex-1"
                />
                <Button
                  type="button"
                  variant="outline"
                  onClick={scrapeJobUrl}
                  disabled={!newApp.job_url.trim() || isScrapingUrl}
                  className="shrink-0"
                >
                  {isScrapingUrl ? '⏳' : '🔍'} {isScrapingUrl ? 'Scraping...' : 'Auto-fill'}
                </Button>
              </div>
              <p className="text-xs text-gray-500 mt-1">
                Paste a job URL and click "Auto-fill" to extract details automatically
              </p>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="text-sm font-medium">Priority</label>
                <Select value={newApp.priority} onValueChange={(value) => setNewApp(prev => ({ ...prev, priority: value }))}>
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="high">High</SelectItem>
                    <SelectItem value="medium">Medium</SelectItem>
                    <SelectItem value="low">Low</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div>
                <label className="text-sm font-medium">Deadline</label>
                <Input
                  type="date"
                  value={newApp.deadline}
                  onChange={(e) => setNewApp(prev => ({ ...prev, deadline: e.target.value }))}
                />
              </div>
            </div>
            <div>
              <label className="text-sm font-medium">Tags (comma-separated)</label>
              <Input
                value={newApp.tags}
                onChange={(e) => setNewApp(prev => ({ ...prev, tags: e.target.value }))}
                placeholder="remote, startup, ai"
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setShowNewApp(false)}>
                Cancel
              </Button>
              <Button
                onClick={createApplication}
                disabled={!newApp.company_name || !newApp.job_title || isLoading}
              >
                {isLoading ? 'Creating...' : 'Create Application'}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>

      {/* Research Dialog */}
      <Dialog open={showResearch} onOpenChange={setShowResearch}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>Company Research - {selectedApp?.company_name}</DialogTitle>
          </DialogHeader>
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="text-sm font-medium">Company Size</label>
                <Input
                  value={research.size}
                  onChange={(e) => setResearch(prev => ({ ...prev, size: e.target.value }))}
                  placeholder="e.g., 50-100 employees"
                />
              </div>
              <div>
                <label className="text-sm font-medium">Stage</label>
                <Input
                  value={research.stage}
                  onChange={(e) => setResearch(prev => ({ ...prev, stage: e.target.value }))}
                  placeholder="e.g., Series B, Public"
                />
              </div>
            </div>
            <div>
              <label className="text-sm font-medium">Culture & Values</label>
              <Input
                value={research.culture}
                onChange={(e) => setResearch(prev => ({ ...prev, culture: e.target.value }))}
                placeholder="e.g., Fast-paced, data-driven, remote-first"
              />
            </div>
            <div>
              <label className="text-sm font-medium">Tech Stack (comma-separated)</label>
              <Input
                value={research.tech_stack}
                onChange={(e) => setResearch(prev => ({ ...prev, tech_stack: e.target.value }))}
                placeholder="React, Python, AWS, PostgreSQL"
              />
            </div>
            <div>
              <label className="text-sm font-medium">Key Requirements (comma-separated)</label>
              <Input
                value={research.requirements}
                onChange={(e) => setResearch(prev => ({ ...prev, requirements: e.target.value }))}
                placeholder="5+ years experience, system design, leadership"
              />
            </div>
            <div>
              <label className="text-sm font-medium">Notes</label>
              <Textarea
                value={research.notes}
                onChange={(e) => setResearch(prev => ({ ...prev, notes: e.target.value }))}
                placeholder="Additional research notes, company news, insights..."
                rows={4}
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setShowResearch(false)}>
                Cancel
              </Button>
              <Button onClick={updateResearch} disabled={isLoading}>
                {isLoading ? 'Saving...' : 'Save Research'}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>

      {/* Outreach Dialog */}
      <Dialog open={showOutreach} onOpenChange={setShowOutreach}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add Outreach Contact</DialogTitle>
          </DialogHeader>
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="text-sm font-medium">Name *</label>
                <Input
                  value={newContact.name}
                  onChange={(e) => setNewContact(prev => ({ ...prev, name: e.target.value }))}
                  placeholder="John Doe"
                />
              </div>
              <div>
                <label className="text-sm font-medium">Role</label>
                <Input
                  value={newContact.role}
                  onChange={(e) => setNewContact(prev => ({ ...prev, role: e.target.value }))}
                  placeholder="Engineering Manager"
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="text-sm font-medium">Email</label>
                <Input
                  value={newContact.email}
                  onChange={(e) => setNewContact(prev => ({ ...prev, email: e.target.value }))}
                  placeholder="john@company.com"
                />
              </div>
              <div>
                <label className="text-sm font-medium">LinkedIn URL</label>
                <Input
                  value={newContact.linkedin_url}
                  onChange={(e) => setNewContact(prev => ({ ...prev, linkedin_url: e.target.value }))}
                  placeholder="https://linkedin.com/in/johndoe"
                />
              </div>
            </div>
            <div>
              <label className="text-sm font-medium">Outreach Method</label>
              <Select value={newContact.outreach_method} onValueChange={(value) => setNewContact(prev => ({ ...prev, outreach_method: value }))}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="linkedin">LinkedIn</SelectItem>
                  <SelectItem value="email">Email</SelectItem>
                  <SelectItem value="referral">Referral</SelectItem>
                  <SelectItem value="cold_call">Cold Call</SelectItem>
                  <SelectItem value="other">Other</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div>
              <label className="text-sm font-medium">Message Subject</label>
              <Input
                value={newContact.message_subject}
                onChange={(e) => setNewContact(prev => ({ ...prev, message_subject: e.target.value }))}
                placeholder="Interested in Software Engineer role"
              />
            </div>
            <div>
              <label className="text-sm font-medium">Message Content</label>
              <Textarea
                value={newContact.message_content}
                onChange={(e) => setNewContact(prev => ({ ...prev, message_content: e.target.value }))}
                placeholder="Hi John, I'm interested in the Software Engineer position..."
                rows={3}
              />
            </div>
            <div>
              <label className="text-sm font-medium">Relationship Context</label>
              <Input
                value={newContact.relationship_context}
                onChange={(e) => setNewContact(prev => ({ ...prev, relationship_context: e.target.value }))}
                placeholder="Found through mutual connection, company website, etc."
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setShowOutreach(false)}>
                Cancel
              </Button>
              <Button
                onClick={addOutreachContact}
                disabled={!newContact.name || isLoading}
              >
                {isLoading ? 'Adding...' : 'Add Contact'}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}