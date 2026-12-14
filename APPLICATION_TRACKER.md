# Job Application Tracker

A simple, practical job application tracker integrated into Me Inc. that helps you manage your job search process from research to offer.

## What We Built

Instead of the complex Market Scout system, we created a focused application tracker that helps you:

1. **Track Applications** - Manage all your job applications in one place
2. **Auto-Extract Job Details** - Paste any job URL and automatically extract company, title, requirements, and tech stack
3. **Research Companies** - Record company size, stage, culture, tech stack, and requirements
4. **Track Outreach** - Keep track of who you've reached out to, when, and how
5. **Get AI Resume Suggestions** - Based on your company research, get AI-powered suggestions for resume customization
6. **Monitor Progress** - Track application status from researching → applied → interview → offer
7. **Persistent Data** - All data saved in SQLite database, persists between runs

## Features

### Application Management
- Create applications with company name, job title, URL, deadline, priority, and tags
- Update status through the pipeline: researching, applied, phone_screen, interview, offer, rejected, withdrawn
- Filter and organize by status, priority, and tags

### Company Research
- Record company details:
  - Size and stage
  - Culture and values
  - Tech stack
  - Key requirements
  - Free-form notes
- All research is stored with the application for easy reference

### Outreach Tracking
- Track every person you reach out to:
  - Name, role, email, LinkedIn
  - Outreach method (LinkedIn, email, referral, cold call)
  - Message content and subject
  - Response tracking
  - Relationship context (how you found them)
- Monitor outreach status: sent, responded, no_response, bounced

### AI-Powered Resume Suggestions
- Generate resume customization suggestions based on:
  - Your company research
  - Job requirements
  - Your current resume
- Get specific skills to highlight
- Receive actionable suggestions for tailoring your resume

### Timeline View
- See the complete history of your application
- Track status changes
- View all outreach activities chronologically

## How to Use

### 1. Start the Application

**Backend:**
```bash
cd backend
source ../venv/bin/activate
uvicorn app.main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm run dev
```

Visit http://localhost:3001

### 2. Create Your First Application

1. Click the "📋 Job Applications" tab
2. Click "+ New" to create an application
3. **Option A - Auto-extract from URL:**
   - Paste a job URL (LinkedIn, Indeed, Lever, Greenhouse, etc.)
   - Click "🔍 Auto-fill" to automatically extract details
   - Review and adjust the auto-filled information
4. **Option B - Manual entry:**
   - Company name (required)
   - Job title (required)
   - Job URL (optional)
   - Priority (high/medium/low)
   - Deadline (optional)
   - Tags (comma-separated)

### 3. Research the Company

1. Select your application from the list
2. Go to the "🔍 Research" tab
3. Click "✏️ Edit Research"
4. Fill in:
   - Company size (e.g., "50-100 employees")
   - Stage (e.g., "Series B", "Public")
   - Culture (e.g., "Fast-paced, data-driven")
   - Tech stack (comma-separated)
   - Key requirements (comma-separated)
   - Notes (free-form research)

### 4. Track Your Outreach

1. Go to the "👥 Outreach" tab
2. Click "+ Add Contact"
3. Record:
   - Contact name and role
   - Email and LinkedIn
   - Outreach method
   - Message subject and content
   - How you found them

### 5. Get AI Resume Suggestions

1. Make sure you have a resume uploaded in the Resume Coach tab
2. Go to the "📄 Resume" tab in your application
3. Click "🤖 Get AI Suggestions"
4. Review the AI analysis:
   - Overall fit analysis
   - Skills to highlight
   - Specific suggestions for customization

### 6. Update Application Status

As you progress through the interview process, update the status using the dropdown at the top:
- **Researching** - Initial research phase
- **Applied** - Application submitted
- **Phone Screen** - Initial phone call scheduled
- **Interview** - In interview process
- **Offer** - Received an offer
- **Rejected** - Application rejected
- **Withdrawn** - You withdrew your application

## Database Schema

### JobApplication
- Tracks the main application with company, role, status, priority
- Stores company research as JSON
- Links to resume versions
- Stores AI-generated resume suggestions

### OutreachContact
- Tracks each person you reach out to
- Records outreach method, message, and responses
- Tracks follow-up dates and counts

### ApplicationStatusHistory
- Automatically tracks all status changes
- Records when and why status changed

### CompanyIntelligence (Future)
- Reusable company research across applications
- Shared intelligence for companies you apply to multiple times

## API Endpoints

### Applications
- `POST /api/applications` - Create new application
- `GET /api/applications` - List all applications (with filters)
- `GET /api/applications/{id}` - Get specific application
- `PATCH /api/applications/{id}` - Update application
- `DELETE /api/applications/{id}` - Delete application

### Research
- `POST /api/applications/{id}/research` - Update company research
- `POST /api/applications/{id}/notes` - Add research notes

### Outreach
- `POST /api/applications/{id}/outreach` - Add outreach contact
- `GET /api/applications/{id}/outreach` - List all contacts
- `PATCH /api/outreach/{contact_id}` - Update contact

### AI Features
- `POST /api/applications/{id}/resume-suggestions` - Generate AI suggestions

### Analytics
- `GET /api/applications/stats` - Get application statistics
- `GET /api/applications/{id}/timeline` - Get application timeline

## Tech Stack

**Backend:**
- FastAPI - REST API
- SQLAlchemy - ORM
- PostgreSQL - Database
- DSPy - AI-powered resume analysis

**Frontend:**
- Next.js 15 - React framework
- Tailwind CSS - Styling
- shadcn/ui - UI components
- Radix UI - Accessible components

## Future Enhancements

- **Timeline visualization** - Visual timeline of application progress
- **Email integration** - Track emails automatically
- **Calendar integration** - Sync interview dates
- **Analytics dashboard** - Success rates, response times, etc.
- **Company intelligence sharing** - Reuse research across applications
- **Bulk operations** - Update multiple applications at once
- **Export functionality** - Export to CSV, PDF
- **Reminders** - Automated follow-up reminders
- **Chrome extension** - Quick-add from job boards

## Why This Approach?

Instead of building a complex job scraping and discovery system (Market Scout), we focused on what you actually need day-to-day:

1. **Simple tracking** - Know where each application stands
2. **Organized research** - Keep all your company research in one place
3. **Outreach management** - Track who you've talked to and when
4. **AI assistance** - Get smart suggestions without complexity

This is a tool you'll actually use every day, not a system that tries to do everything.

## Getting Started

1. Upload your resume in the Resume Coach tab
2. Create your first application
3. Research the company and record your findings
4. Get AI suggestions for resume customization
5. Track your outreach and progress

Good luck with your job search! 🚀

## Recent Applications

### Hopmap - Technical Co-founder (YC Cofounder Matching)
**Added:** December 19, 2025  
**Status:** Researching  
**Priority:** High  
**URL:** https://www.startupschool.org/cofounder-matching/candidate/hhnnBW3lvI

**About the Opportunity:**
Leonardo Corte reached out via YC's Cofounder matching platform looking for a technical co-founder for Hopmap, a networking app for tech professionals. The app unifies personal networks with AI-powered pathfinding using the theory of six degrees of separation.

**Founder Background:**
- 6 years in Web3, 3 years in startup ecosystem
- 2000+ person global network
- Former K-12 edtech founder, worked at Staaake NYC
- Published 9 books on business/entrepreneurship
- Strong educational background (Wharton, multiple university specializations)
- Edge fund scout for sustainability startups

**Product Concept:**
- Networking app for tech professionals
- Personal network mapping with AI agent
- Uses 6 degrees of separation theory for connection pathfinding
- NFC business cards integration
- Private notes and tags for contacts
- Validated with 50-person community

**Why Interesting:**
- Similar to our Conductor/Superposition work
- Strong alignment with our networking/connection tools experience
- Technical co-founder role with 50/50 equity split
- Full-time commitment opportunity
- Pre-seed stage with clear product vision

**Next Steps:**
- Schedule call to discuss technical architecture
- Understand specific technical requirements and stack
- Assess product-market fit and differentiation from existing tools
- Evaluate equity structure and commitment expectations
