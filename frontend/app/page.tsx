'use client';

import { useState, useRef, useEffect } from 'react';
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Textarea } from "@/components/ui/textarea";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import ApplicationTracker from "@/components/ApplicationTracker";
import MetricsDashboard from "@/components/MetricsDashboard";

// Type definitions for our resume schema
interface Accomplishment {
  raw_text: string;
  refined_components?: {
    action?: string;
    impact?: string;
  };
  tags?: string[];
}

// Version types
interface ResumeVersionItem {
  version_id: string;
  version_name: string;
  version_number: number;
  targeted_role_type?: string;
  targeted_company?: string;
  is_master: boolean;
  performance_metrics?: {
    views: number;
    applications: number;
    interviews: number;
    offers: number;
  };
  created_at?: string;
}

interface WorkExperience {
  company: string;
  role: string;
  dates?: string;
  location?: string;
  accomplishments?: Accomplishment[];
}

interface Education {
  institution: string;
  degree: string;
  field?: string;
  dates?: string;
  gpa?: string;
  highlights?: string[];
}

interface Project {
  name: string;
  description?: string;
  technologies?: string[];
  url?: string;
}

interface Certification {
  name: string;
  issuer?: string;
  date?: string;
}

interface Publication {
  title: string;
  authors?: string;
  venue?: string;
  date?: string;
  url?: string;
  description?: string;
}

interface Award {
  title: string;
  issuer?: string;
  date?: string;
  description?: string;
}

interface Patent {
  title: string;
  number?: string;
  date?: string;
  description?: string;
}

interface Language {
  language: string;
  proficiency?: string;
}

interface Volunteer {
  organization: string;
  role?: string;
  dates?: string;
  description?: string;
}

interface ResumeData {
  basics: {
    name: string;
    email?: string;
    phone?: string;
    location?: string;
    linkedin?: string;
    github?: string;
    website?: string;
    summary?: string;
  };
  work_experience: WorkExperience[];
  education?: Education[];
  skills?: {
    languages?: string[];
    frameworks?: string[];
    tools?: string[];
    cloud?: string[];
    other?: string[];
  };
  projects?: Project[];
  certifications?: Certification[];
  publications?: Publication[];
  awards?: Award[];
  patents?: Patent[];
  languages?: Language[];
  volunteer?: Volunteer[];
  meta?: {
    years_experience?: number;
    core_archetype?: string;
    primary_domain?: string;
  };
}

// Pending critique context for refinement
interface PendingCritique {
  expIndex: number;
  accIndex: number;
  originalText: string;
  question: string;
}

// Editable field component
interface EditableFieldProps {
  value: string;
  onSave: (value: string) => void;
  multiline?: boolean;
  className?: string;
}

function EditableField({ value, onSave, multiline = false, className = '' }: EditableFieldProps) {
  const [isEditing, setIsEditing] = useState(false);
  const [editValue, setEditValue] = useState(value);
  const inputRef = useRef<HTMLTextAreaElement | HTMLInputElement>(null);

  const handleClick = () => {
    setIsEditing(true);
    setEditValue(value);
    setTimeout(() => inputRef.current?.focus(), 0);
  };

  const handleSave = () => {
    onSave(editValue);
    setIsEditing(false);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey && !multiline) {
      e.preventDefault();
      handleSave();
    }
    if (e.key === 'Escape') {
      setIsEditing(false);
      setEditValue(value);
    }
  };

  if (isEditing) {
    return (
      <div className="relative">
        {multiline ? (
          <textarea
            ref={inputRef as React.RefObject<HTMLTextAreaElement>}
            value={editValue}
            onChange={(e) => setEditValue(e.target.value)}
            onBlur={handleSave}
            onKeyDown={handleKeyDown}
            className={`w-full p-1 border border-blue-400 rounded bg-blue-50 focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none ${className}`}
            rows={3}
          />
        ) : (
          <input
            ref={inputRef as React.RefObject<HTMLInputElement>}
            type="text"
            value={editValue}
            onChange={(e) => setEditValue(e.target.value)}
            onBlur={handleSave}
            onKeyDown={handleKeyDown}
            className={`w-full p-1 border border-blue-400 rounded bg-blue-50 focus:outline-none focus:ring-2 focus:ring-blue-500 ${className}`}
          />
        )}
      </div>
    );
  }

  return (
    <span
      onClick={handleClick}
      className={`cursor-pointer hover:bg-amber-100 hover:outline hover:outline-2 hover:outline-amber-400 rounded px-0.5 transition-all ${className}`}
      title="Click to edit"
    >
      {value || <span className="text-gray-400 italic">Click to add</span>}
    </span>
  );
}

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export default function ResumeBuilder() {
  const [messages, setMessages] = useState<{
    role: 'user' | 'agent';
    content: string;
    action?: { type: 'review'; changeId: string }
  }[]>([
    { role: 'agent', content: "👋 Hello! I'm your Resume Coach powered by AI.\n\n**How to use:**\n1. 📄 Upload your resume PDF\n2. ✨ Click \"Critique\" on any bullet to get STAR analysis\n3. 💬 Answer my questions to improve your bullets\n4. ✏️ Click any text to edit directly\n5. 📑 Use **Versions** to create tailored resumes\n\nLet's make your resume stand out!" }
  ]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isCritiquing, setIsCritiquing] = useState(false);
  const [activeSection, setActiveSection] = useState<string | null>(null);
  const [profileId, setProfileId] = useState<string | null>(null);
  const [pendingCritique, setPendingCritique] = useState<PendingCritique | null>(null);
  const [activeBullet, setActiveBullet] = useState<{ expIndex: number; accIndex: number } | null>(null);

  // Pending Agentic Changes
  interface PendingChange {
    id: string;
    field: string; // 'basics.summary' or 'exp-0-acc-2'
    original: string;
    proposed: string;
    reason: string;
  }
  const [pendingChanges, setPendingChanges] = useState<PendingChange[]>([]);

  const scrollRef = useRef<HTMLDivElement>(null);

  // Version management state
  const [versions, setVersions] = useState<ResumeVersionItem[]>([]);
  const [currentVersionId, setCurrentVersionId] = useState<string | null>(null);
  const [showVersionPanel, setShowVersionPanel] = useState(false);
  const [showCreateVersion, setShowCreateVersion] = useState(false);
  const [newVersionName, setNewVersionName] = useState('');
  const [newVersionRole, setNewVersionRole] = useState('');
  const [newVersionCompany, setNewVersionCompany] = useState('');
  const [newVersionFounder, setNewVersionFounder] = useState('');
  const [isVersionLoading, setIsVersionLoading] = useState(false);

  // Tab control and transfer state
  const [activeTab, setActiveTab] = useState('resume');
  const [transferredSuggestions, setTransferredSuggestions] = useState<any>(null);
  const [transferContext, setTransferContext] = useState<any>(null);

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  // Handle transfer from Application Tracker to Resume Coach
  const handleTransferToResumeCoach = (suggestions: any, applicationContext: any) => {
    setTransferredSuggestions(suggestions);
    setTransferContext(applicationContext);
    setActiveTab('resume');
    
    // Add a message to the chat explaining the transfer
    setMessages(prev => [...prev, {
      role: 'agent',
      content: `🎯 **Transferred from ${applicationContext.company} Application**

I've received AI suggestions for tailoring your resume to **${applicationContext.company} - ${applicationContext.role}**.

**Analysis:** ${suggestions.analysis}

**Skills to Highlight:** ${suggestions.skills_to_highlight?.join(', ') || 'None specified'}

${suggestions.missing_skills?.length > 0 ? `**Missing Skills:** ${suggestions.missing_skills.join(', ')}` : ''}

**Key Suggestions:**
${suggestions.suggestions?.map((s: string, i: number) => `${i + 1}. ${s}`).join('\n') || 'None provided'}

${suggestions.red_flags?.length > 0 ? `**⚠️ Potential Concerns:**
${suggestions.red_flags.map((f: string, i: number) => `• ${f}`).join('\n')}` : ''}

---

🔄 **Next Steps:**
1. I'll help you apply these suggestions to specific resume sections
2. Click "✨ Critique" on bullets that need improvement
3. Use the version system to save your tailored resume

Ready to start improving your resume for this application?`
    }]);
  };

  // Apply transferred suggestions as pending changes
  const applyTransferredSuggestions = () => {
    if (!transferredSuggestions || !transferContext) return;

    const newPending: PendingChange[] = [];

    // If there's a draft summary, add it as a pending change
    if (transferredSuggestions.draft_summary) {
      newPending.push({
        id: `transfer-summary-${Math.random().toString(36).substr(2, 9)}`,
        field: 'basics.summary',
        original: resumeData.basics.summary || '',
        proposed: transferredSuggestions.draft_summary,
        reason: `Tailored for ${transferContext.company} - ${transferContext.role}`
      });
    }

    // If there are draft bullets, add them as pending changes
    if (transferredSuggestions.draft_bullets && Array.isArray(transferredSuggestions.draft_bullets)) {
      transferredSuggestions.draft_bullets.forEach((bullet: any, i: number) => {
        // Try to match with existing bullets
        const latestExp = resumeData.work_experience[0];
        if (latestExp && latestExp.accomplishments) {
          const accIndex = latestExp.accomplishments.findIndex(a => 
            bullet.original && a.raw_text.includes(bullet.original.substring(0, 20))
          );
          if (accIndex >= 0) {
            newPending.push({
              id: `transfer-bullet-${0}-${accIndex}-${Math.random().toString(36).substr(2, 9)}`,
              field: `exp-0-acc-${accIndex}`,
              original: latestExp.accomplishments[accIndex].raw_text,
              proposed: bullet.revised,
              reason: bullet.reason || `Optimized for ${transferContext.company}`
            });
          }
        }
      });
    }

    if (newPending.length > 0) {
      setPendingChanges(newPending);
      setMessages(prev => [...prev, {
        role: 'agent',
        content: `✨ **Ready to Review ${newPending.length} Suggestions**

I've prepared specific changes to your resume based on the ${transferContext.company} analysis. Let's review them one by one.

👇 **First suggestion:**`,
        action: { type: 'review', changeId: newPending[0].id }
      }]);
    }

    // Clear the transferred suggestions
    setTransferredSuggestions(null);
    setTransferContext(null);
  };

  // Load profile from URL if present
  useEffect(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      const pid = params.get('pid');
      if (pid) {
        setProfileId(pid);
      }
    }
  }, []);

  // Load resume data when profileId changes
  useEffect(() => {
    if (profileId) {
      fetch(`${API_BASE}/api/resume/${profileId}`)
        .then(res => res.json())
        .then(data => {
          setResumeData({
            basics: data.content.basics || { name: "Unknown", summary: "" },
            work_experience: data.content.work_experience || [],
            education: data.content.education || [],
            skills: data.content.skills || {},
            projects: data.content.projects || [],
            certifications: data.content.certifications || [],
            publications: data.content.publications || [],
            awards: data.content.awards || [],
            patents: data.content.patents || [],
            languages: data.content.languages || [],
            volunteer: data.content.volunteer || [],
            meta: data.content.meta || {}
          });
          
          // Only show welcome message if it's from URL, not from upload
          if (typeof window !== 'undefined') {
            const params = new URLSearchParams(window.location.search);
            if (params.get('pid')) {
            setMessages(prev => [...prev, {
              role: 'agent',
              content: `👋 Welcome back! I've loaded your profile: **${data.content.basics?.name || 'Unknown'}**

Your resume is ready for editing and customization. You can:
• Click "✨ Critique" on any bullet point for AI feedback
• Create tailored versions for specific job applications
• Edit any text by clicking on it directly

Ready to improve your resume?`
            }]);
            }
          }
        })
        .catch(err => console.error("Failed to load profile", err));
    }
  }, [profileId]);

  // Resume State
  const [resumeData, setResumeData] = useState<ResumeData>({
    basics: {
      name: "Your Name",
      email: "email@example.com",
      summary: "Upload your resume to see it rendered here. Click any text to edit!"
    },
    work_experience: []
  });

  // Update helpers
  const updateBasics = (field: keyof ResumeData['basics'], value: string) => {
    setResumeData(prev => ({
      ...prev,
      basics: { ...prev.basics, [field]: value }
    }));
  };

  const updateWorkExperience = (expIndex: number, field: keyof WorkExperience, value: string) => {
    setResumeData(prev => ({
      ...prev,
      work_experience: prev.work_experience.map((exp, i) =>
        i === expIndex ? { ...exp, [field]: value } : exp
      )
    }));
  };

  const updateAccomplishment = (expIndex: number, accIndex: number, value: string) => {
    setResumeData(prev => ({
      ...prev,
      work_experience: prev.work_experience.map((exp, i) =>
        i === expIndex ? {
          ...exp,
          accomplishments: exp.accomplishments?.map((acc, j) =>
            j === accIndex ? { ...acc, raw_text: value } : acc
          )
        } : exp
      )
    }));
  };

  const updateEducation = (eduIndex: number, field: keyof Education, value: string) => {
    setResumeData(prev => ({
      ...prev,
      education: prev.education?.map((edu, i) =>
        i === eduIndex ? { ...edu, [field]: value } : edu
      )
    }));
  };

  // =========================================================================
  // Version Management Functions
  // =========================================================================

  // Fetch versions when profile changes
  useEffect(() => {
    if (profileId) {
      fetchVersions();
    }
  }, [profileId]);

  const fetchVersions = async () => {
    if (!profileId) return;

    try {
      const response = await fetch(`${API_BASE}/api/resume/${profileId}/versions`);
      if (response.ok) {
        const data = await response.json();
        setVersions(data);
      }
    } catch (error) {
      console.error('Error fetching versions:', error);
    }
  };

  const createVersion = async () => {
    if (!profileId || !newVersionName.trim()) return;

    setIsVersionLoading(true);
    try {
      const response = await fetch(`${API_BASE}/api/versions`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          profile_id: profileId,
          version_name: newVersionName,
          targeted_role_type: newVersionRole || undefined,
          targeted_company: newVersionCompany || undefined,
          content_overrides: resumeData
        })
      });

      if (!response.ok) {
        throw new Error('Failed to create version');
      }

      const newVersion = await response.json();

      setMessages(prev => [...prev, {
        role: 'agent',
        content: `📑 **Version Created!**

**${newVersion.version_name}** (v${newVersion.version_number})
${newVersion.targeted_role_type ? `🎯 Role: ${newVersion.targeted_role_type}` : ''}
${newVersion.targeted_company ? `🏢 Company: ${newVersion.targeted_company}` : ''}

Your current resume state has been saved as a new version. You can switch between versions anytime!`
      }]);

      // Refresh versions list
      await fetchVersions();

      // If we have tailored info, run fit analysis
      if (newVersionCompany || newVersionFounder) {
        setMessages(prev => [...prev, {
          role: 'agent',
          content: `🧠 **Analyzing fit** for ${newVersionCompany}...\n\nReading founder profile and checking alignment...`
        }]);

        try {
          const tailorResponse = await fetch(`${API_BASE}/api/guide/tailor`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              profile_id: profileId,
              target_company: newVersionCompany || "Target Company",
              founder_profile: newVersionFounder
            })
          });

          const analysis = await tailorResponse.json();

          // Queue up drafts if available
          const newPending: PendingChange[] = [];

          if (analysis.draft_summary) {
            newPending.push({
              id: `summary-${Math.random().toString(36).substr(2, 9)}`,
              field: 'basics.summary',
              original: resumeData.basics.summary || '',
              proposed: analysis.draft_summary,
              reason: "Tailored to target company values"
            });
          }

          if (analysis.draft_bullets && Array.isArray(analysis.draft_bullets)) {
            analysis.draft_bullets.forEach((b: any, i: number) => {
              // Find matching original bullet to strict match? Or just append?
              // For now, let's assume the agent returns {original, revised} strictly
              // We need to find the index. simplified: assume strictly ordered or provided
              // Actually, the simplest way is for the agent to provide enough context or we fuzzy match.
              // Let's use the 'experience_highlights' heuristic: we sent the first 3 bullets of latest role.
              // So index is likely relative to that.

              // Hack: Just propose them and let user confirm. We know it's latest role (index 0).
              // We need to match the original text to find the exact index.
              const latestExp = resumeData.work_experience[0];
              if (latestExp && latestExp.accomplishments) {
                const accIndex = latestExp.accomplishments.findIndex(a => a.raw_text.includes(b.original.substring(0, 20)));
                if (accIndex >= 0) {
                  newPending.push({
                    id: `bullet-${0}-${accIndex}-${Math.random().toString(36).substr(2, 9)}`,
                    field: `exp-0-acc-${accIndex}`,
                    original: latestExp.accomplishments[accIndex].raw_text,
                    proposed: b.revised,
                    reason: b.reason || "Impact optimization"
                  });
                }
              }
            });
          }

          setPendingChanges(newPending);

          let messageContent = `🎯 **Tailored Suggestions**
              
**Analysis:**
${analysis.analysis}

**Key Skills:** ${analysis.skills_to_highlight.join(', ')}

I have drafted **${newPending.length} suggested changes** for your resume.
`;

          if (newPending.length > 0) {
            messageContent += `\n👇 **Let's review them one by one.**`;
          } else {
            messageContent += `\n_No specific text revisions generated. You can edit manually based on the suggestions!_`;
          }

          setMessages(prev => [...prev, {
            role: 'agent',
            content: messageContent,
            action: newPending.length > 0 ? { type: 'review', changeId: newPending[0].id } : undefined
          }]);

        } catch (err) {
          console.error("Tailor analysis failed", err);
        }
      }

      // Reset form
      setNewVersionName('');
      setNewVersionRole('');
      setNewVersionCompany('');
      setNewVersionFounder('');
      setShowCreateVersion(false);

    } catch (error) {
      console.error('Error creating version:', error);
      setMessages(prev => [...prev, {
        role: 'agent',
        content: `❌ **Error creating version**: ${error instanceof Error ? error.message : 'Unknown error'}`
      }]);
    } finally {
      setIsVersionLoading(false);
    }
  };

  const loadVersion = async (versionId: string) => {
    setIsVersionLoading(true);
    try {
      const response = await fetch(`${API_BASE}/api/versions/${versionId}`);
      if (!response.ok) {
        throw new Error('Failed to load version');
      }

      const version = await response.json();

      // Update resume data with version content
      setResumeData({
        basics: version.content.basics || { name: "Unknown", summary: "" },
        work_experience: version.content.work_experience || [],
        education: version.content.education || [],
        skills: version.content.skills || {},
        projects: version.content.projects || [],
        certifications: version.content.certifications || [],
        publications: version.content.publications || [],
        awards: version.content.awards || [],
        patents: version.content.patents || [],
        languages: version.content.languages || [],
        volunteer: version.content.volunteer || [],
        meta: version.content.meta || {}
      });

      setCurrentVersionId(versionId);
      setShowVersionPanel(false);

      setMessages(prev => [...prev, {
        role: 'agent',
        content: `📑 **Loaded: ${version.version_name}** (v${version.version_number})
${version.targeted_role_type ? `\n🎯 Targeted for: ${version.targeted_role_type}` : ''}
${version.targeted_company ? `\n🏢 Company: ${version.targeted_company}` : ''}
${version.is_master ? '\n⭐ This is your master profile' : ''}

You're now viewing this version. Any edits will update this version.`
      }]);

      // Track view
      await fetch(`${API_BASE}/api/versions/${versionId}/track/views`, { method: 'POST' });

    } catch (error) {
      console.error('Error loading version:', error);
      setMessages(prev => [...prev, {
        role: 'agent',
        content: `❌ **Error loading version**: ${error instanceof Error ? error.message : 'Unknown error'}`
      }]);
    } finally {
      setIsVersionLoading(false);
    }
  };

  const createMasterVersion = async () => {
    if (!profileId) return;

    setIsVersionLoading(true);
    try {
      const response = await fetch(`${API_BASE}/api/resume/${profileId}/master-version`, {
        method: 'POST'
      });

      if (!response.ok) {
        throw new Error('Failed to create master version');
      }

      const version = await response.json();

      setMessages(prev => [...prev, {
        role: 'agent',
        content: `⭐ **Master Version ${version.version_number > 1 ? 'Updated' : 'Created'}!**

Your master profile has been ${version.version_number > 1 ? 'updated with the latest content' : 'saved'}. This serves as your base resume for creating tailored versions.`
      }]);

      await fetchVersions();

    } catch (error) {
      console.error('Error creating master version:', error);
    } finally {
      setIsVersionLoading(false);
    }
  };

  const duplicateVersion = async (versionId: string, versionName: string) => {
    setIsVersionLoading(true);
    try {
      const response = await fetch(
        `${API_BASE}/api/versions/${versionId}/duplicate?new_name=${encodeURIComponent(versionName + ' (Copy)')}`,
        { method: 'POST' }
      );

      if (!response.ok) {
        throw new Error('Failed to duplicate version');
      }

      setMessages(prev => [...prev, {
        role: 'agent',
        content: `📋 **Version Duplicated!**

A copy of "${versionName}" has been created. You can now customize it independently.`
      }]);

      await fetchVersions();

    } catch (error) {
      console.error('Error duplicating version:', error);
    } finally {
      setIsVersionLoading(false);
    }
  };

  const deleteVersion = async (versionId: string, versionName: string) => {
    if (!confirm(`Are you sure you want to delete "${versionName}"?`)) return;

    setIsVersionLoading(true);
    try {
      const response = await fetch(`${API_BASE}/api/versions/${versionId}`, {
        method: 'DELETE'
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to delete version');
      }

      if (currentVersionId === versionId) {
        setCurrentVersionId(null);
      }

      setMessages(prev => [...prev, {
        role: 'agent',
        content: `🗑️ **Version Deleted**

"${versionName}" has been removed.`
      }]);

      await fetchVersions();

    } catch (error) {
      console.error('Error deleting version:', error);
      setMessages(prev => [...prev, {
        role: 'agent',
        content: `❌ **Error**: ${error instanceof Error ? error.message : 'Cannot delete this version'}`
      }]);
    } finally {
      setIsVersionLoading(false);
    }
  };

  // Critique a bullet point using DSPy Agent
  const handleCritique = async (expIndex: number, accIndex: number, bulletText: string, company: string) => {
    setIsCritiquing(true);
    setActiveBullet({ expIndex, accIndex });

    const domain = resumeData.meta?.primary_domain || "General";
    const yearsExp = resumeData.meta?.years_experience || 5;

    setMessages(prev => [...prev, {
      role: 'user',
      content: `✨ **Critique this bullet** from ${company}:\n\n"${bulletText}"`
    }]);

    try {
      const response = await fetch(`${API_BASE}/api/guide/critique`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          bullet_text: bulletText,
          domain: domain,
          years_experience: yearsExp
        })
      });

      if (!response.ok) {
        const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
        throw new Error(error.detail || 'Critique failed');
      }

      const data = await response.json();

      // Store pending critique for refinement
      setPendingCritique({
        expIndex,
        accIndex,
        originalText: bulletText,
        question: data.question
      });

      // Format the critique response
      const missingComponents = Array.isArray(data.missing_components)
        ? data.missing_components.join(', ')
        : data.missing_components;

      setMessages(prev => [...prev, {
        role: 'agent',
        content: `🔍 **STAR Analysis**

**Missing Components:** ${missingComponents || 'None identified'}

**Critique:** ${data.critique}

---

💭 **To improve this bullet, please answer:**

${data.question}

_Type your answer below and I'll rewrite the bullet for you._`
      }]);

    } catch (error) {
      console.error('Critique error:', error);
      setMessages(prev => [...prev, {
        role: 'agent',
        content: `❌ **Error**: ${error instanceof Error ? error.message : 'Failed to critique'}

**Troubleshooting:**
• Is the backend running? \`uvicorn app.main:app --reload\`
• Is \`dspy-ai\` installed? \`pip install dspy-ai\`
• Check your \`OPENAI_API_KEY\` in \`.env\``
      }]);
      setPendingCritique(null);
    } finally {
      setIsCritiquing(false);
    }
  };

  // Handle user's answer to refine the bullet
  const handleRefine = async (answer: string) => {
    if (!pendingCritique) return;

    setIsLoading(true);
    const domain = resumeData.meta?.primary_domain || "General";

    try {
      const response = await fetch(`${API_BASE}/api/guide/refine`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          original_text: pendingCritique.originalText,
          context_answer: answer,
          domain: domain
        })
      });

      if (!response.ok) {
        const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
        throw new Error(error.detail || 'Refine failed');
      }

      const data = await response.json();

      // Update the bullet in resume
      updateAccomplishment(
        pendingCritique.expIndex,
        pendingCritique.accIndex,
        data.refined_text
      );

      // Highlight the updated section
      setActiveSection('experience');
      setTimeout(() => setActiveSection(null), 3000);

      setMessages(prev => [...prev, {
        role: 'agent',
        content: `✅ **Bullet Refined!**

**Before:**
"${pendingCritique.originalText}"

**After:**
"${data.refined_text}"

---

**Why it's better:** ${data.reasoning}

_The bullet has been updated in your resume. Click another bullet to continue improving!_`
      }]);

      setPendingCritique(null);
      setActiveBullet(null);

    } catch (error) {
      console.error('Refine error:', error);
      setMessages(prev => [...prev, {
        role: 'agent',
        content: `❌ **Error refining**: ${error instanceof Error ? error.message : 'Failed to refine'}`
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  // Handle Review Actions
  const handleAcceptChange = (change: PendingChange) => {
    // Apply change
    if (change.field === 'basics.summary') {
      updateBasics('summary', change.proposed);
    } else if (change.field.startsWith('exp-')) {
      const [_, expIdx, __, accIdx] = change.field.split('-');
      updateAccomplishment(parseInt(expIdx), parseInt(accIdx), change.proposed);
    }

    // Remove from pending
    const nextPending = pendingChanges.filter(p => p.id !== change.id);
    setPendingChanges(nextPending);

    // Prompt next or finish
    if (nextPending.length > 0) {
      setMessages(prev => [...prev, {
        role: 'agent',
        content: `✅ **Updated!** Next suggestion:\n\nFor: "${nextPending[0].original.substring(0, 50)}..."\n\n**Draft:** "${nextPending[0].proposed}"`,
        action: { type: 'review', changeId: nextPending[0].id }
      }]);
    } else {
      setMessages(prev => [...prev, {
        role: 'agent',
        content: "🎉 **All changes reviewed!** Your tailored version is ready."
      }]);
    }
  };

  const handleRejectChange = (change: PendingChange) => {
    // Just remove
    const nextPending = pendingChanges.filter(p => p.id !== change.id);
    setPendingChanges(nextPending);

    if (nextPending.length > 0) {
      setMessages(prev => [...prev, {
        role: 'agent',
        content: `Skipped. Next suggestion:\n\nFor: "${nextPending[0].original.substring(0, 50)}..."\n\n**Draft:** "${nextPending[0].proposed}"`,
        action: { type: 'review', changeId: nextPending[0].id }
      }]);
    } else {
      setMessages(prev => [...prev, {
        role: 'agent',
        content: "All suggestions reviewed."
      }]);
    }
  };

  const handleSend = async () => {
    if (!input.trim()) return;

    const userMessage = input.trim();
    setMessages(prev => [...prev, { role: 'user', content: userMessage }]);
    setInput('');

    // If we have a pending critique, treat this as the answer
    if (pendingCritique) {
      await handleRefine(userMessage);
      return;
    }

    // Otherwise, provide helpful guidance
    setIsLoading(true);
    setTimeout(() => {
      setMessages(prev => [...prev, {
        role: 'agent',
        content: `I understand! Here's how I can help:

🎯 **To improve a specific bullet:**
Click the "✨ Critique" button next to any bullet point in your resume preview.

✏️ **To edit directly:**
Click on any text in the resume to edit it inline.

📄 **To start fresh:**
Upload a new resume PDF using the button above.

What would you like to do?`
      }]);
      setIsLoading(false);
    }, 500);
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setMessages(prev => [...prev, {
        role: 'agent',
        content: "⚠️ Please upload a PDF file."
      }]);
      return;
    }

    setIsLoading(true);
    setPendingCritique(null);
    setActiveBullet(null);

    const uploadStartTime = Date.now();
    const fileSizeMB = (file.size / (1024 * 1024)).toFixed(2);

    setMessages(prev => [...prev, {
      role: 'user',
      content: `📤 Uploading **${file.name}** (${fileSizeMB} MB)...`
    }]);

    try {
      const formData = new FormData();
      formData.append('file', file);

      const response = await fetch(`${API_BASE}/api/resume/upload`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
        throw new Error(error.detail || `Upload failed with status ${response.status}`);
      }

      const data = await response.json();
      setProfileId(data.profile_id);

      // Update resume state with all parsed data
      setResumeData({
        basics: data.content.basics || { name: "Unknown", summary: "" },
        work_experience: data.content.work_experience || [],
        education: data.content.education || [],
        skills: data.content.skills || {},
        projects: data.content.projects || [],
        certifications: data.content.certifications || [],
        publications: data.content.publications || [],
        awards: data.content.awards || [],
        patents: data.content.patents || [],
        languages: data.content.languages || [],
        volunteer: data.content.volunteer || [],
        meta: data.content.meta || {}
      });

      // Build detailed success message with performance metrics
      const uploadDuration = ((Date.now() - uploadStartTime) / 1000).toFixed(1);
      const yearsExp = data.content.meta?.years_experience || 0;
      const archetype = data.content.meta?.core_archetype || "professional";
      const domain = data.content.meta?.primary_domain || "";
      const expCount = data.content.work_experience?.length || 0;
      const bulletCount = data.content.work_experience?.reduce((acc: number, exp: WorkExperience) =>
        acc + (exp.accomplishments?.length || 0), 0) || 0;

      setMessages(prev => [...prev, {
        role: 'agent',
        content: `✅ **Resume parsed successfully!**

📊 **Profile:** ${data.content.basics?.name || 'Unknown'}
⏱️ **Experience:** ~${yearsExp} years (${archetype})${domain ? ` in ${domain}` : ''}
📝 **Found:** ${expCount} roles with **${bulletCount} bullet points**
🚀 **Processing time:** ${uploadDuration}s (${fileSizeMB} MB)

---

🎯 **Next Step:** Click the **"✨ Critique"** button next to any bullet point to get AI-powered feedback using the STAR methodology.

I'll analyze what's missing and ask targeted questions to help you write stronger bullets!`
      }]);

      setActiveSection('experience');
      setTimeout(() => setActiveSection(null), 2000);

    } catch (error) {
      console.error('Upload error:', error);
      setMessages(prev => [...prev, {
        role: 'agent',
        content: `❌ **Error**: ${error instanceof Error ? error.message : 'Failed to parse resume'}

**Troubleshooting:**
1. Backend running? \`cd backend && uvicorn app.main:app --reload\`
2. API key set? Check \`backend/.env\` has valid \`OPENAI_API_KEY\`
3. PDF has text? (Not scanned/image-based)`
      }]);
    } finally {
      setIsLoading(false);
      e.target.value = '';
    }
  };

  // Render all skills
  const renderSkills = () => {
    if (!resumeData.skills) return null;

    const skillCategories = [
      { key: 'languages', label: 'Languages', items: resumeData.skills.languages },
      { key: 'frameworks', label: 'Frameworks', items: resumeData.skills.frameworks },
      { key: 'tools', label: 'Tools', items: resumeData.skills.tools },
      { key: 'cloud', label: 'Cloud', items: resumeData.skills.cloud },
      { key: 'other', label: 'Other', items: resumeData.skills.other },
    ].filter(cat => cat.items && cat.items.length > 0);

    if (skillCategories.length === 0) return null;

    return (
      <div className="mb-6">
        <h2 className="text-lg font-bold uppercase tracking-wider text-slate-900 mb-3 border-b-2 border-slate-200 pb-1">
          Skills
        </h2>
        <div className="space-y-2">
          {skillCategories.map(cat => (
            <div key={cat.key} className="flex flex-wrap gap-1 items-center">
              <span className="text-xs font-semibold text-slate-500 w-20">{cat.label}:</span>
              {cat.items?.map((skill, i) => (
                <span
                  key={i}
                  className="px-2 py-0.5 bg-slate-100 text-slate-700 text-xs rounded border border-slate-200"
                >
                  {skill}
                </span>
              ))}
            </div>
          ))}
        </div>
      </div>
    );
  };

  return (
    <div className="h-screen bg-gradient-to-br from-slate-100 to-slate-200 p-4">
      <Tabs value={activeTab} onValueChange={setActiveTab} className="h-full flex flex-col">
        <TabsList className="grid w-full grid-cols-3 mb-4">
          <TabsTrigger value="resume">📄 Resume Coach</TabsTrigger>
          <TabsTrigger value="applications">📋 Job Applications</TabsTrigger>
          <TabsTrigger value="metrics">📊 Performance</TabsTrigger>
        </TabsList>
        
        <TabsContent value="resume" className="flex-1 flex gap-4">
          {/* Left: Chat Interface */}
          <Card className="w-2/5 flex flex-col h-full shadow-xl">
        <CardHeader className="flex flex-row justify-between items-center bg-white border-b px-6 py-4">
          <CardTitle className="flex items-center gap-2">
            <span className="text-2xl">🎯</span>
            <span>Resume Coach</span>
            {pendingCritique && (
              <span className="text-xs text-purple-600 bg-purple-50 px-2 py-1 rounded-full ml-2 animate-pulse">
                Awaiting answer...
              </span>
            )}
            {profileId && !pendingCritique && (
              <span className="text-xs text-green-600 bg-green-50 px-2 py-1 rounded-full ml-2">
                ✓ Saved
              </span>
            )}
            {transferredSuggestions && transferContext && (
              <span className="text-xs text-purple-600 bg-purple-50 px-2 py-1 rounded-full ml-2 animate-pulse">
                🎯 {transferContext.company} Suggestions
              </span>
            )}
          </CardTitle>
          <div className="relative">
            <input
              type="file"
              className="absolute inset-0 w-full h-full opacity-0 cursor-pointer disabled:cursor-not-allowed"
              accept=".pdf"
              onChange={handleUpload}
              disabled={isLoading || isCritiquing}
            />
            <Button
              variant="outline"
              size="sm"
              disabled={isLoading || isCritiquing}
              className={isLoading ? 'animate-pulse' : ''}
            >
              {isLoading ? '⏳ Processing...' : '📄 Upload PDF'}
            </Button>
          </div>
        </CardHeader>

        <CardContent className="flex-1 flex flex-col gap-4 overflow-hidden pt-4">
          <ScrollArea className="flex-1 pr-4" ref={scrollRef}>
            <div className="flex flex-col gap-4">
              {messages.map((msg, i) => (
                <div
                  key={i}
                  className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div
                    className={`max-w-[90%] p-4 rounded-2xl whitespace-pre-wrap text-sm leading-relaxed ${msg.role === 'user'
                      ? 'bg-slate-900 text-white rounded-br-md'
                      : 'bg-white text-slate-700 shadow-sm border border-slate-100 rounded-bl-md'
                      }`}
                  >
                    {msg.content}
                    {msg.action && msg.action.type === 'review' && (
                      <div className="mt-3 flex gap-2 pt-3 border-t border-slate-100">
                        {(() => {
                          const change = pendingChanges.find(p => p.id === msg.action?.changeId);
                          if (!change) return <span className="text-xs text-slate-400 italic">Review completed</span>;
                          return (
                            <>
                              <Button size="sm" className="bg-green-600 hover:bg-green-700 text-white" onClick={() => handleAcceptChange(change)}>Accept</Button>
                              <Button size="sm" variant="ghost" onClick={() => handleRejectChange(change)}>Dismiss</Button>
                            </>
                          )
                        })()}
                      </div>
                    )}
                  </div>
                </div>
              ))}
              {(isLoading || isCritiquing) && (
                <div className="flex justify-start">
                  <div className="bg-white text-slate-600 p-4 rounded-2xl rounded-bl-md shadow-sm border border-slate-100 flex items-center gap-2">
                    <div className="flex gap-1">
                      <span className="w-2 h-2 bg-purple-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }}></span>
                      <span className="w-2 h-2 bg-purple-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }}></span>
                      <span className="w-2 h-2 bg-purple-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }}></span>
                    </div>
                    <span className="text-sm">{isCritiquing ? 'Analyzing with STAR methodology...' : 'Processing...'}</span>
                  </div>
                </div>
              )}
            </div>
          </ScrollArea>

          {/* Apply Transferred Suggestions Button */}
          {transferredSuggestions && transferContext && (
            <div className="px-4 py-3 bg-purple-50 border border-purple-200 rounded-lg">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-medium text-purple-800">
                    🎯 Ready to apply {transferContext.company} suggestions?
                  </p>
                  <p className="text-xs text-purple-600 mt-1">
                    I'll help you review and apply the AI recommendations
                  </p>
                </div>
                <Button
                  onClick={applyTransferredSuggestions}
                  size="sm"
                  className="bg-purple-600 hover:bg-purple-700 text-white"
                >
                  ✨ Start Review
                </Button>
              </div>
            </div>
          )}

          <div className="flex gap-2 pt-2 border-t">
            <Textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={pendingCritique
                ? "Type your answer to improve the bullet..."
                : "Ask about your resume or click Critique on a bullet..."}
              className={`resize-none min-h-[60px] ${pendingCritique ? 'border-purple-300 focus:border-purple-500' : ''}`}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  handleSend();
                }
              }}
            />
            <Button
              onClick={handleSend}
              className={`h-auto px-6 ${pendingCritique ? 'bg-purple-600 hover:bg-purple-700' : ''}`}
              disabled={!input.trim() || isLoading || isCritiquing}
            >
              {pendingCritique ? 'Refine' : 'Send'}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Right: Live Editable Preview */}
      <Card className="w-3/5 h-full flex flex-col bg-slate-50 shadow-xl">
        <CardHeader className="flex flex-row justify-between items-center border-b bg-white">
          <CardTitle className="flex items-center gap-2">
            <span className="text-xl">📄</span>
            Resume Preview
            <span className="text-xs text-amber-600 bg-amber-50 px-2 py-1 rounded-full">
              ✏️ Click to edit
            </span>
          </CardTitle>
          <div className="flex items-center gap-2">
            {/* Version indicator & controls */}
            {profileId && (
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setShowVersionPanel(!showVersionPanel)}
                  className="text-xs"
                >
                  📑 Versions {versions.length > 0 && `(${versions.length})`}
                </Button>
                {currentVersionId && (
                  <span className="text-xs text-blue-600 bg-blue-50 px-2 py-1 rounded-full">
                    v{versions.find(v => v.version_id === currentVersionId)?.version_number || '?'}
                  </span>
                )}
              </div>
            )}
            {resumeData.meta?.years_experience !== undefined && (
              <span className="text-xs text-slate-500 bg-slate-100 px-3 py-1 rounded-full">
                {resumeData.meta.years_experience}y · {resumeData.meta.core_archetype}
                {resumeData.meta.primary_domain && ` · ${resumeData.meta.primary_domain}`}
              </span>
            )}
          </div>
        </CardHeader>

        {/* Version Management Panel */}
        {showVersionPanel && profileId && (
          <div className="border-b bg-gradient-to-r from-blue-50 to-indigo-50 p-4">
            <div className="flex items-center justify-between mb-3">
              <h3 className="font-semibold text-slate-800 flex items-center gap-2">
                📑 Resume Versions
              </h3>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={createMasterVersion}
                  disabled={isVersionLoading}
                  className="text-xs"
                >
                  ⭐ Save as Master
                </Button>
                <Button
                  size="sm"
                  onClick={() => setShowCreateVersion(!showCreateVersion)}
                  disabled={isVersionLoading}
                  className="text-xs bg-blue-600 hover:bg-blue-700"
                >
                  + New Version
                </Button>
              </div>
            </div>

            {/* Create Version Form */}
            {showCreateVersion && (
              <div className="bg-white rounded-lg p-4 mb-3 border border-blue-200 shadow-sm">
                <h4 className="font-medium text-sm mb-3 text-slate-700">Create Tailored Version</h4>
                <div className="grid grid-cols-3 gap-3">
                  <div>
                    <label className="text-xs text-slate-500 block mb-1">Version Name *</label>
                    <Input
                      placeholder="e.g., Google SWE Application"
                      value={newVersionName}
                      onChange={(e) => setNewVersionName(e.target.value)}
                      className="text-sm"
                    />
                  </div>
                  <div>
                    <label className="text-xs text-slate-500 block mb-1">Target Role</label>
                    <Input
                      placeholder="e.g., Senior Engineer"
                      value={newVersionRole}
                      onChange={(e) => setNewVersionRole(e.target.value)}
                      className="text-sm"
                    />
                  </div>
                  <div>
                    <label className="text-xs text-slate-500 block mb-1">Target Company</label>
                    <Input
                      placeholder="e.g., Google"
                      value={newVersionCompany}
                      onChange={(e) => setNewVersionCompany(e.target.value)}
                      className="text-sm"
                    />
                  </div>
                </div>
                <div className="mt-3">
                  <label className="text-xs text-slate-500 block mb-1">Founder / Hiring Manager Profile (Optional)</label>
                  <Textarea
                    placeholder="Paste bio, tweets, or notes about the founder's values (e.g., 'Sam Altman: intense focus on AGI')"
                    value={newVersionFounder}
                    onChange={(e) => setNewVersionFounder(e.target.value)}
                    className="text-sm h-20 resize-none"
                  />
                </div>
                <div className="flex justify-end gap-2 mt-3">
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => setShowCreateVersion(false)}
                    className="text-xs"
                  >
                    Cancel
                  </Button>
                  <Button
                    size="sm"
                    onClick={createVersion}
                    disabled={!newVersionName.trim() || isVersionLoading}
                    className="text-xs"
                  >
                    {isVersionLoading ? 'Creating...' : 'Create Version'}
                  </Button>
                </div>
              </div>
            )}

            {/* Versions List */}
            {versions.length > 0 ? (
              <div className="space-y-2 max-h-48 overflow-y-auto">
                {versions.map((version) => (
                  <div
                    key={version.version_id}
                    className={`flex items-center justify-between p-3 rounded-lg border transition-all ${currentVersionId === version.version_id
                      ? 'bg-blue-100 border-blue-300'
                      : 'bg-white border-slate-200 hover:border-blue-200 hover:bg-blue-50/50'
                      }`}
                  >
                    <div className="flex-1">
                      <div className="flex items-center gap-2">
                        <span className="font-medium text-sm text-slate-800">
                          {version.version_name}
                        </span>
                        <span className="text-xs text-slate-400">v{version.version_number}</span>
                        {version.is_master && (
                          <span className="text-xs bg-yellow-100 text-yellow-700 px-1.5 py-0.5 rounded">
                            ⭐ Master
                          </span>
                        )}
                        {currentVersionId === version.version_id && (
                          <span className="text-xs bg-blue-200 text-blue-700 px-1.5 py-0.5 rounded">
                            Active
                          </span>
                        )}
                      </div>
                      <div className="flex items-center gap-3 mt-1">
                        {version.targeted_role_type && (
                          <span className="text-xs text-slate-500">🎯 {version.targeted_role_type}</span>
                        )}
                        {version.targeted_company && (
                          <span className="text-xs text-slate-500">🏢 {version.targeted_company}</span>
                        )}
                        {version.performance_metrics && (
                          <span className="text-xs text-slate-400">
                            👁 {version.performance_metrics.views} ·
                            📤 {version.performance_metrics.applications} ·
                            💼 {version.performance_metrics.interviews}
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-1">
                      {currentVersionId !== version.version_id && (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => loadVersion(version.version_id)}
                          disabled={isVersionLoading}
                          className="text-xs h-7 px-2"
                        >
                          Load
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => duplicateVersion(version.version_id, version.version_name)}
                        disabled={isVersionLoading}
                        className="text-xs h-7 px-2"
                        title="Duplicate"
                      >
                        📋
                      </Button>
                      {!version.is_master && (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => deleteVersion(version.version_id, version.version_name)}
                          disabled={isVersionLoading}
                          className="text-xs h-7 px-2 text-red-500 hover:text-red-700 hover:bg-red-50"
                          title="Delete"
                        >
                          🗑️
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-center py-4 text-slate-500 text-sm bg-white rounded-lg border border-dashed">
                <p>No versions yet. Create your first version to track different resume variations!</p>
                <p className="text-xs mt-1 text-slate-400">
                  💡 Tip: Create versions for different job applications or role types
                </p>
              </div>
            )}
          </div>
        )}

        <CardContent className="flex-1 overflow-auto p-6">
          {/* Resume Document */}
          <div className="bg-white max-w-[800px] mx-auto shadow-lg p-8 text-sm text-slate-800 font-serif border border-slate-200 min-h-full">

            {/* Header */}
            <div className="border-b-2 border-slate-300 pb-4 mb-6">
              <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
                <EditableField
                  value={resumeData.basics.name}
                  onSave={(v) => updateBasics('name', v)}
                  className="text-2xl font-bold"
                />
              </h1>
              <div className="flex flex-wrap gap-x-4 gap-y-1 mt-2 text-slate-600 text-xs">
                {resumeData.basics.email && (
                  <span className="flex items-center gap-1">
                    ✉️ <EditableField value={resumeData.basics.email} onSave={(v) => updateBasics('email', v)} />
                  </span>
                )}
                {resumeData.basics.phone && (
                  <span className="flex items-center gap-1">
                    📞 <EditableField value={resumeData.basics.phone} onSave={(v) => updateBasics('phone', v)} />
                  </span>
                )}
                {resumeData.basics.location && (
                  <span className="flex items-center gap-1">
                    📍 <EditableField value={resumeData.basics.location} onSave={(v) => updateBasics('location', v)} />
                  </span>
                )}
                {resumeData.basics.linkedin && (
                  <span className="flex items-center gap-1">🔗 LinkedIn</span>
                )}
                {resumeData.basics.github && (
                  <span className="flex items-center gap-1">💻 GitHub</span>
                )}
              </div>
              {resumeData.basics.summary && (
                <div className="mt-4 text-slate-700 leading-relaxed text-sm">
                  <EditableField
                    value={(() => {
                      const change = pendingChanges.find(p => p.field === 'basics.summary');
                      return change ? change.proposed : resumeData.basics.summary;
                    })()}
                    onSave={(v) => updateBasics('summary', v)}
                    multiline
                    className={pendingChanges.some(p => p.field === 'basics.summary') ? "bg-amber-100 ring-2 ring-amber-400" : ""}
                  />
                  {pendingChanges.some(p => p.field === 'basics.summary') && (
                    <div className="text-xs text-amber-600 font-semibold mt-1">✨ Suggested Update (Review in Chat)</div>
                  )}
                </div>
              )}
            </div>

            {/* Experience Section */}
            {resumeData.work_experience.length > 0 && (
              <div
                className={`mb-6 transition-all duration-500 rounded-lg ${activeSection === 'experience'
                  ? 'ring-2 ring-amber-400 ring-offset-4 bg-amber-50/30 p-4 -mx-4'
                  : ''
                  }`}
              >
                <h2 className="text-lg font-bold uppercase tracking-wider text-slate-900 mb-4 border-b-2 border-slate-200 pb-1">
                  Experience
                </h2>
                <div className="space-y-5">
                  {resumeData.work_experience.map((exp, i) => (
                    <div key={i} className="group">
                      <div className="flex justify-between items-baseline mb-1">
                        <h3 className="font-bold text-base text-slate-900">
                          <EditableField
                            value={exp.company}
                            onSave={(v) => updateWorkExperience(i, 'company', v)}
                            className="font-bold"
                          />
                        </h3>
                        <span className="text-slate-500 text-xs whitespace-nowrap ml-2">
                          <EditableField
                            value={exp.dates || ''}
                            onSave={(v) => updateWorkExperience(i, 'dates', v)}
                          />
                        </span>
                      </div>
                      <div className="font-semibold text-slate-600 text-sm mb-2">
                        <EditableField
                          value={exp.role}
                          onSave={(v) => updateWorkExperience(i, 'role', v)}
                        />
                        {exp.location && (
                          <span className="font-normal text-slate-400">
                            {' · '}
                            <EditableField
                              value={exp.location}
                              onSave={(v) => updateWorkExperience(i, 'location', v)}
                            />
                          </span>
                        )}
                      </div>
                      {exp.accomplishments && exp.accomplishments.length > 0 && (
                        <ul className="space-y-2">
                          {exp.accomplishments.map((acc, j) => {
                            const isActive = activeBullet?.expIndex === i && activeBullet?.accIndex === j;
                            return (
                              <li
                                key={j}
                                className={`flex items-start gap-2 group/bullet p-2 -ml-2 rounded-lg transition-all ${isActive ? 'bg-purple-50 ring-2 ring-purple-300' : 'hover:bg-slate-50'
                                  }`}
                              >
                                <span className="text-slate-400 mt-0.5">•</span>
                                <div className="flex-1 text-slate-700 leading-relaxed text-sm">
                                  <EditableField
                                    value={(() => {
                                      const change = pendingChanges.find(p => p.field === `exp-${i}-acc-${j}`);
                                      return change ? change.proposed : acc.raw_text;
                                    })()}
                                    onSave={(v) => updateAccomplishment(i, j, v)}
                                    multiline
                                    className={pendingChanges.some(p => p.field === `exp-${i}-acc-${j}`) ? "bg-amber-100 ring-2 ring-amber-400" : ""}
                                  />
                                  {pendingChanges.some(p => p.field === `exp-${i}-acc-${j}`) && (
                                    <div className="text-xs text-amber-600 font-semibold mt-1">✨ Suggested Update (Review in Chat)</div>
                                  )}
                                </div>
                                <button
                                  onClick={() => handleCritique(i, j, acc.raw_text, exp.company)}
                                  disabled={isCritiquing || isLoading}
                                  className={`opacity-0 group-hover/bullet:opacity-100 transition-opacity shrink-0 px-2 py-1 text-xs rounded-full font-medium ${isActive
                                    ? 'bg-purple-600 text-white opacity-100'
                                    : 'bg-purple-100 text-purple-700 hover:bg-purple-200'
                                    } disabled:opacity-50`}
                                  title="Get AI feedback on this bullet"
                                >
                                  ✨ Critique
                                </button>
                              </li>
                            );
                          })}
                        </ul>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Skills Section */}
            {renderSkills()}

            {/* Projects Section */}
            {resumeData.projects && resumeData.projects.length > 0 && (
              <div className="mb-6">
                <h2 className="text-lg font-bold uppercase tracking-wider text-slate-900 mb-3 border-b-2 border-slate-200 pb-1">
                  Projects
                </h2>
                <div className="space-y-3">
                  {resumeData.projects.map((project, i) => (
                    <div key={i}>
                      <div className="flex items-baseline gap-2">
                        <h3 className="font-bold text-slate-900">{project.name}</h3>
                        {project.technologies && (
                          <span className="text-xs text-slate-500">
                            ({project.technologies.join(', ')})
                          </span>
                        )}
                      </div>
                      {project.description && (
                        <p className="text-slate-700 text-sm">{project.description}</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Publications Section */}
            {resumeData.publications && resumeData.publications.length > 0 && (
              <div className="mb-6">
                <h2 className="text-lg font-bold uppercase tracking-wider text-slate-900 mb-3 border-b-2 border-slate-200 pb-1">
                  Publications
                </h2>
                <div className="space-y-3">
                  {resumeData.publications.map((pub, i) => (
                    <div key={i} className="text-sm">
                      <h3 className="font-bold text-slate-900">{pub.title}</h3>
                      {pub.authors && (
                        <p className="text-slate-600 italic">{pub.authors}</p>
                      )}
                      <div className="flex flex-wrap gap-x-3 text-slate-500 text-xs mt-1">
                        {pub.venue && <span>{pub.venue}</span>}
                        {pub.date && <span>• {pub.date}</span>}
                        {pub.url && (
                          <a href={pub.url} target="_blank" rel="noopener noreferrer" className="text-blue-600 hover:underline">
                            🔗 Link
                          </a>
                        )}
                      </div>
                      {pub.description && (
                        <p className="text-slate-600 mt-1">{pub.description}</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Patents Section */}
            {resumeData.patents && resumeData.patents.length > 0 && (
              <div className="mb-6">
                <h2 className="text-lg font-bold uppercase tracking-wider text-slate-900 mb-3 border-b-2 border-slate-200 pb-1">
                  Patents
                </h2>
                <div className="space-y-3">
                  {resumeData.patents.map((patent, i) => (
                    <div key={i} className="text-sm">
                      <div className="flex items-baseline gap-2">
                        <h3 className="font-bold text-slate-900">{patent.title}</h3>
                        {patent.number && (
                          <span className="text-xs text-slate-500">#{patent.number}</span>
                        )}
                      </div>
                      {patent.date && (
                        <span className="text-slate-500 text-xs">{patent.date}</span>
                      )}
                      {patent.description && (
                        <p className="text-slate-600 mt-1">{patent.description}</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Certifications Section */}
            {resumeData.certifications && resumeData.certifications.length > 0 && (
              <div className="mb-6">
                <h2 className="text-lg font-bold uppercase tracking-wider text-slate-900 mb-3 border-b-2 border-slate-200 pb-1">
                  Certifications
                </h2>
                <div className="space-y-2">
                  {resumeData.certifications.map((cert, i) => (
                    <div key={i} className="flex justify-between items-baseline text-sm">
                      <div>
                        <span className="font-semibold text-slate-900">{cert.name}</span>
                        {cert.issuer && (
                          <span className="text-slate-500"> — {cert.issuer}</span>
                        )}
                      </div>
                      {cert.date && (
                        <span className="text-slate-500 text-xs">{cert.date}</span>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Awards Section */}
            {resumeData.awards && resumeData.awards.length > 0 && (
              <div className="mb-6">
                <h2 className="text-lg font-bold uppercase tracking-wider text-slate-900 mb-3 border-b-2 border-slate-200 pb-1">
                  Awards & Honors
                </h2>
                <div className="space-y-2">
                  {resumeData.awards.map((award, i) => (
                    <div key={i} className="text-sm">
                      <div className="flex justify-between items-baseline">
                        <div>
                          <span className="font-semibold text-slate-900">{award.title}</span>
                          {award.issuer && (
                            <span className="text-slate-500"> — {award.issuer}</span>
                          )}
                        </div>
                        {award.date && (
                          <span className="text-slate-500 text-xs">{award.date}</span>
                        )}
                      </div>
                      {award.description && (
                        <p className="text-slate-600 text-xs mt-1">{award.description}</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Volunteer Section */}
            {resumeData.volunteer && resumeData.volunteer.length > 0 && (
              <div className="mb-6">
                <h2 className="text-lg font-bold uppercase tracking-wider text-slate-900 mb-3 border-b-2 border-slate-200 pb-1">
                  Volunteer Experience
                </h2>
                <div className="space-y-3">
                  {resumeData.volunteer.map((vol, i) => (
                    <div key={i} className="text-sm">
                      <div className="flex justify-between items-baseline">
                        <div>
                          <span className="font-bold text-slate-900">{vol.organization}</span>
                          {vol.role && (
                            <span className="text-slate-600"> — {vol.role}</span>
                          )}
                        </div>
                        {vol.dates && (
                          <span className="text-slate-500 text-xs">{vol.dates}</span>
                        )}
                      </div>
                      {vol.description && (
                        <p className="text-slate-600 mt-1">{vol.description}</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Education Section */}
            {resumeData.education && resumeData.education.length > 0 && (
              <div className="mb-6">
                <h2 className="text-lg font-bold uppercase tracking-wider text-slate-900 mb-3 border-b-2 border-slate-200 pb-1">
                  Education
                </h2>
                <div className="space-y-3">
                  {resumeData.education.map((edu, i) => (
                    <div key={i} className="flex justify-between items-baseline">
                      <div>
                        <h3 className="font-bold text-slate-900">
                          <EditableField
                            value={edu.institution}
                            onSave={(v) => updateEducation(i, 'institution', v)}
                          />
                        </h3>
                        <div className="text-slate-600 text-sm">
                          <EditableField
                            value={edu.degree}
                            onSave={(v) => updateEducation(i, 'degree', v)}
                          />
                          {edu.field && (
                            <>
                              {' in '}
                              <EditableField
                                value={edu.field}
                                onSave={(v) => updateEducation(i, 'field', v)}
                              />
                            </>
                          )}
                          {edu.gpa && <span className="text-slate-400"> · GPA: {edu.gpa}</span>}
                        </div>
                      </div>
                      <span className="text-slate-500 text-xs whitespace-nowrap ml-2">
                        <EditableField
                          value={edu.dates || ''}
                          onSave={(v) => updateEducation(i, 'dates', v)}
                        />
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Languages Section */}
            {resumeData.languages && resumeData.languages.length > 0 && (
              <div className="mb-6">
                <h2 className="text-lg font-bold uppercase tracking-wider text-slate-900 mb-3 border-b-2 border-slate-200 pb-1">
                  Languages
                </h2>
                <div className="flex flex-wrap gap-3">
                  {resumeData.languages.map((lang, i) => (
                    <div key={i} className="text-sm">
                      <span className="font-semibold text-slate-900">{lang.language}</span>
                      {lang.proficiency && (
                        <span className="text-slate-500"> ({lang.proficiency})</span>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Empty State */}
            {resumeData.work_experience.length === 0 && !resumeData.education?.length && (
              <div className="flex flex-col items-center justify-center py-16 text-slate-400">
                <span className="text-5xl mb-4">📄</span>
                <p className="text-center text-lg">
                  Upload your resume PDF to see it<br />beautifully rendered and editable
                </p>
                <p className="text-center text-sm mt-2">
                  Then click <span className="text-purple-500 font-medium">✨ Critique</span> on any bullet<br />
                  to get AI-powered feedback!
                </p>
              </div>
            )}
          </div>
        </CardContent>
      </Card>
        </TabsContent>
        
        <TabsContent value="applications" className="flex-1">
          <ApplicationTracker 
            profileId={profileId} 
            onTransferToResumeCoach={handleTransferToResumeCoach}
          />
        </TabsContent>
        
        <TabsContent value="metrics" className="flex-1">
          <div className="h-full overflow-auto p-4">
            <MetricsDashboard />
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
}
