"""
Job URL Scraper Service

Automatically extracts job details from job posting URLs
"""

import httpx
from bs4 import BeautifulSoup
import re
from typing import Dict, Optional
from urllib.parse import urlparse


class JobScraper:
    """Service to scrape job details from URLs"""
    
    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
    
    async def scrape_job_details(self, url: str) -> Dict:
        """
        Scrape job details from a URL
        Returns a dictionary with extracted information
        """
        try:
            async with httpx.AsyncClient(headers=self.headers, timeout=10.0) as client:
                response = await client.get(url)
                response.raise_for_status()
                
                soup = BeautifulSoup(response.text, 'html.parser')
                domain = urlparse(url).netloc.lower()
                
                # Try different extraction strategies based on the domain
                if 'linkedin.com' in domain:
                    return self._extract_linkedin(soup, url)
                elif 'indeed.com' in domain:
                    return self._extract_indeed(soup, url)
                elif 'glassdoor.com' in domain:
                    return self._extract_glassdoor(soup, url)
                elif 'lever.co' in domain:
                    return self._extract_lever(soup, url)
                elif 'greenhouse.io' in domain:
                    return self._extract_greenhouse(soup, url)
                else:
                    return self._extract_generic(soup, url)
                    
        except Exception as e:
            return {
                'error': f'Failed to scrape job details: {str(e)}',
                'url': url
            }
    
    def _extract_linkedin(self, soup: BeautifulSoup, url: str) -> Dict:
        """Extract job details from LinkedIn"""
        details = {'source': 'LinkedIn', 'url': url}
        
        try:
            # Job title
            title_elem = soup.find('h1', class_='top-card-layout__title') or soup.find('h1')
            if title_elem:
                details['job_title'] = title_elem.get_text(strip=True)
            
            # Company name
            company_elem = soup.find('a', class_='topcard__org-name-link') or soup.find('span', class_='topcard__flavor')
            if company_elem:
                details['company_name'] = company_elem.get_text(strip=True)
            
            # Location
            location_elem = soup.find('span', class_='topcard__flavor--bullet')
            if location_elem:
                details['location'] = location_elem.get_text(strip=True)
            
            # Job description
            desc_elem = soup.find('div', class_='show-more-less-html__markup')
            if desc_elem:
                details['description'] = desc_elem.get_text(strip=True)[:1000]  # Limit length
                
                # Extract skills and requirements from description
                desc_text = desc_elem.get_text().lower()
                details['tech_stack'] = self._extract_tech_stack(desc_text)
                details['requirements'] = self._extract_requirements(desc_text)
            
        except Exception as e:
            details['extraction_error'] = str(e)
        
        return details
    
    def _extract_indeed(self, soup: BeautifulSoup, url: str) -> Dict:
        """Extract job details from Indeed"""
        details = {'source': 'Indeed', 'url': url}
        
        try:
            # Job title
            title_elem = soup.find('h1', class_='jobsearch-JobInfoHeader-title') or soup.find('h1')
            if title_elem:
                details['job_title'] = title_elem.get_text(strip=True)
            
            # Company name
            company_elem = soup.find('div', class_='jobsearch-InlineCompanyRating') or soup.find('span', class_='jobsearch-JobInfoHeader-companyNameSimple')
            if company_elem:
                details['company_name'] = company_elem.get_text(strip=True)
            
            # Location
            location_elem = soup.find('div', class_='jobsearch-JobInfoHeader-subtitle')
            if location_elem:
                details['location'] = location_elem.get_text(strip=True)
            
            # Job description
            desc_elem = soup.find('div', class_='jobsearch-jobDescriptionText')
            if desc_elem:
                details['description'] = desc_elem.get_text(strip=True)[:1000]
                
                desc_text = desc_elem.get_text().lower()
                details['tech_stack'] = self._extract_tech_stack(desc_text)
                details['requirements'] = self._extract_requirements(desc_text)
            
        except Exception as e:
            details['extraction_error'] = str(e)
        
        return details
    
    def _extract_lever(self, soup: BeautifulSoup, url: str) -> Dict:
        """Extract job details from Lever"""
        details = {'source': 'Lever', 'url': url}
        
        try:
            # Job title
            title_elem = soup.find('h2', class_='posting-headline')
            if title_elem:
                details['job_title'] = title_elem.get_text(strip=True)
            
            # Company name - usually in the URL or page title
            company_match = re.search(r'jobs\.lever\.co/([^/]+)', url)
            if company_match:
                details['company_name'] = company_match.group(1).replace('-', ' ').title()
            
            # Location
            location_elem = soup.find('div', class_='posting-categories')
            if location_elem:
                location_text = location_elem.get_text()
                location_match = re.search(r'Location[:\s]*([^•\n]+)', location_text)
                if location_match:
                    details['location'] = location_match.group(1).strip()
            
            # Job description
            desc_elem = soup.find('div', class_='section-wrapper')
            if desc_elem:
                details['description'] = desc_elem.get_text(strip=True)[:1000]
                
                desc_text = desc_elem.get_text().lower()
                details['tech_stack'] = self._extract_tech_stack(desc_text)
                details['requirements'] = self._extract_requirements(desc_text)
            
        except Exception as e:
            details['extraction_error'] = str(e)
        
        return details
    
    def _extract_greenhouse(self, soup: BeautifulSoup, url: str) -> Dict:
        """Extract job details from Greenhouse"""
        details = {'source': 'Greenhouse', 'url': url}
        
        try:
            # Job title
            title_elem = soup.find('h1', class_='app-title')
            if title_elem:
                details['job_title'] = title_elem.get_text(strip=True)
            
            # Company name - usually in the URL
            company_match = re.search(r'boards\.greenhouse\.io/([^/]+)', url)
            if company_match:
                details['company_name'] = company_match.group(1).replace('-', ' ').title()
            
            # Location
            location_elem = soup.find('div', class_='location')
            if location_elem:
                details['location'] = location_elem.get_text(strip=True)
            
            # Job description
            desc_elem = soup.find('div', id='content')
            if desc_elem:
                details['description'] = desc_elem.get_text(strip=True)[:1000]
                
                desc_text = desc_elem.get_text().lower()
                details['tech_stack'] = self._extract_tech_stack(desc_text)
                details['requirements'] = self._extract_requirements(desc_text)
            
        except Exception as e:
            details['extraction_error'] = str(e)
        
        return details
    
    def _extract_generic(self, soup: BeautifulSoup, url: str) -> Dict:
        """Generic extraction for unknown job sites"""
        details = {'source': 'Generic', 'url': url}
        
        try:
            # Try to find job title in common places
            title_elem = (soup.find('h1') or 
                         soup.find('title') or
                         soup.find('h2'))
            if title_elem:
                title_text = title_elem.get_text(strip=True)
                # Clean up title text
                if len(title_text) < 100:  # Reasonable title length
                    details['job_title'] = title_text
            
            # Try to extract company from URL or page
            domain = urlparse(url).netloc
            if domain:
                # Special handling for known domains
                if 'superposition.ai' in domain:
                    details['company_name'] = 'Superposition'
                else:
                    # Remove common prefixes/suffixes
                    company_guess = domain.replace('www.', '').replace('.com', '').replace('.io', '').replace('.co', '')
                    details['company_name'] = company_guess.title()
            
            # Extract meta description for better context
            meta_desc = soup.find('meta', attrs={'name': 'description'})
            if meta_desc and meta_desc.get('content'):
                details['description'] = meta_desc.get('content')
            
            # Look for salary information in the page
            page_text = soup.get_text().lower()
            salary_patterns = [
                r'\$(\d{1,3}(?:,\d{3})*(?:k|,000)?)(?:\s*[-–]\s*\$(\d{1,3}(?:,\d{3})*(?:k|,000)?))?',
                r'(\d{1,3})k?\s*[-–]\s*(\d{1,3})k?\s*(?:base|salary)',
            ]
            
            for pattern in salary_patterns:
                match = re.search(pattern, page_text)
                if match:
                    if len(match.groups()) >= 2 and match.group(2):
                        details['salary_range'] = f"${match.group(1)}-${match.group(2)}"
                    else:
                        details['salary_range'] = f"${match.group(1)}"
                    break
            
            # Look for location information
            location_patterns = [
                r'location[:\s]*([^•\n]+)',
                r'based in ([^•\n]+)',
                r'office[:\s]*([^•\n]+)',
            ]
            
            for pattern in location_patterns:
                match = re.search(pattern, page_text, re.IGNORECASE)
                if match:
                    location = match.group(1).strip()
                    if len(location) < 100:  # Reasonable location length
                        details['location'] = location
                        break
            
            # Look for experience requirements
            exp_patterns = [
                r'(\d+)\+?\s*years?\s*(?:of\s*)?experience',
                r'(\d+)\+?\s*years?\s*in',
                r'minimum\s*(\d+)\s*years?',
                r'at least\s*(\d+)\s*years?'
            ]
            
            for pattern in exp_patterns:
                match = re.search(pattern, page_text, re.IGNORECASE)
                if match:
                    years = match.group(1)
                    details['experience_required'] = f"{years}+ years"
                    break
            
            # Look for job description in common containers
            desc_containers = [
                soup.find('div', class_=re.compile(r'job.*description', re.I)),
                soup.find('div', class_=re.compile(r'description', re.I)),
                soup.find('div', class_=re.compile(r'content', re.I)),
                soup.find('div', class_=re.compile(r'prose', re.I)),  # Common for markdown content
                soup.find('main'),
                soup.find('article')
            ]
            
            for container in desc_containers:
                if container:
                    desc_text = container.get_text(strip=True)
                    if len(desc_text) > 200:  # Reasonable description length
                        details['full_description'] = desc_text[:2000]  # Longer for full description
                        details['tech_stack'] = self._extract_tech_stack(desc_text.lower())
                        details['requirements'] = self._extract_requirements(desc_text.lower())
                        break
            
        except Exception as e:
            details['extraction_error'] = str(e)
        
        return details
    
    def _extract_tech_stack(self, text: str) -> list:
        """Extract technology stack from job description text"""
        tech_keywords = [
            # Programming Languages
            'python', 'javascript', 'java', 'typescript', 'go', 'rust', 'c++', 'c#', 'php', 'ruby', 'swift', 'kotlin',
            # Frontend
            'react', 'vue', 'angular', 'svelte', 'next.js', 'nuxt', 'gatsby', 'tailwind', 'css', 'html',
            # Backend
            'node.js', 'express', 'django', 'flask', 'fastapi', 'spring', 'rails', 'laravel', 'graphql', 'rest api',
            # Databases
            'postgresql', 'mysql', 'mongodb', 'redis', 'elasticsearch', 'cassandra', 'dynamodb', 'sqlite',
            # Cloud & Infrastructure
            'aws', 'azure', 'gcp', 'docker', 'kubernetes', 'terraform', 'jenkins', 'vercel', 'netlify',
            # AI/ML (relevant for this job)
            'openai', 'anthropic', 'langchain', 'llm', 'gpt', 'claude', 'machine learning', 'ai agents',
            # Tools
            'git', 'jira', 'confluence', 'slack', 'figma', 'postman', 'github', 'gitlab'
        ]
        
        found_tech = []
        for tech in tech_keywords:
            if tech in text:
                found_tech.append(tech.title())
        
        return found_tech[:12]  # Limit to top 12
    
    def _extract_requirements(self, text: str) -> list:
        """Extract key requirements from job description"""
        requirements = []
        
        # Look for experience requirements
        exp_patterns = [
            r'(\d+)\+?\s*years?\s*(?:of\s*)?experience',
            r'(\d+)\+?\s*years?\s*in',
            r'minimum\s*(\d+)\s*years?',
            r'at least\s*(\d+)\s*years?'
        ]
        
        for pattern in exp_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                years = match.group(1)
                requirements.append(f"{years}+ years experience")
                break
        
        # Look for degree requirements
        if re.search(r'bachelor|bs|ba|degree', text, re.IGNORECASE):
            requirements.append("Bachelor's degree")
        if re.search(r'master|ms|ma|mba', text, re.IGNORECASE):
            requirements.append("Master's degree")
        
        # Look for specific skills
        skill_patterns = [
            r'experience with ([a-zA-Z\s,]+)',
            r'proficient in ([a-zA-Z\s,]+)',
            r'knowledge of ([a-zA-Z\s,]+)',
            r'familiar with ([a-zA-Z\s,]+)'
        ]
        
        for pattern in skill_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches[:3]:  # Limit to avoid too many
                clean_match = re.sub(r'[^\w\s]', '', match).strip()
                if len(clean_match) < 50:  # Reasonable length
                    requirements.append(clean_match)
        
        return requirements[:8]  # Limit to top 8


# Global instance
job_scraper = JobScraper()


async def scrape_job_from_url(url: str) -> Dict:
    """Convenience function to scrape job details from URL"""
    return await job_scraper.scrape_job_details(url)