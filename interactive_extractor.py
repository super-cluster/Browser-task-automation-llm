"""
Interactive Element Extraction Library

Extracts all interactive elements from a web page and provides
LLM-optimized representations with unique IDs and metadata.
"""

from dataclasses import dataclass, asdict
from typing import List, Dict, Optional, Any, Union
from playwright.async_api import Page, ElementHandle
import json
import hashlib


@dataclass
class InteractiveElement:
    """Represents an interactive element on a web page"""
    id: str                          # Unique ID (e.g., "elem_42")
    type: str                        # "button", "link", "input", etc.
    label: str                       # Visible text or aria-label
    selector: str                    # CSS selector
    xpath: str                       # XPath selector
    attributes: Dict[str, str]       # Relevant attributes
    position: Dict[str, float]       # x, y, width, height
    is_visible: bool                 # Visibility status
    context: Optional[str] = None    # Surrounding text for context
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return asdict(self)


class InteractiveExtractor:
    """
    Extracts all interactive elements from a web page.
    
    Detects:
    - Standard elements (a, button, input, select, textarea)
    - Elements with event listeners (onclick, etc.)
    - Elements with pointer cursor
    - Framework-specific handlers (React, Vue)
    """
    
    def __init__(self):
        self.extraction_script = self._build_extraction_script()
    
    def _build_extraction_script(self) -> str:
        """Build JavaScript for element extraction"""
        return """
        () => {
            // Helper: Check if element is visible
            function isVisible(el) {
                if (!el) return false;
                const style = window.getComputedStyle(el);
                const rect = el.getBoundingClientRect();
                
                return style.display !== 'none' &&
                       style.visibility !== 'hidden' &&
                       style.opacity !== '0' &&
                       rect.width > 0 &&
                       rect.height > 0;
            }
            
            // Helper: Get element label/text
            function getLabel(el) {
                // Priority order for label extraction
                return el.getAttribute('aria-label') ||
                       el.getAttribute('title') ||
                       el.getAttribute('placeholder') ||
                       el.getAttribute('alt') ||
                       el.innerText?.trim().slice(0, 100) ||
                       el.value ||
                       el.getAttribute('name') ||
                       '';
            }
            
            // Helper: Get surrounding context
            function getContext(el) {
                const parent = el.parentElement;
                if (!parent) return '';
                
                // Get text from parent, excluding this element's text
                const parentText = parent.innerText || '';
                const elementText = el.innerText || '';
                return parentText.replace(elementText, '').trim().slice(0, 50);
            }
            
            // Helper: Generate CSS selector
            function getCssSelector(el) {
                if (el.id) return '#' + el.id;
                
                const path = [];
                let current = el;
                
                while (current && current.nodeType === Node.ELEMENT_NODE) {
                    let selector = current.nodeName.toLowerCase();
                    
                    // Handle className for both HTML and SVG elements
                    if (current.className) {
                        // For SVG elements, className is an object with baseVal property
                        const classValue = typeof current.className === 'string' 
                            ? current.className 
                            : current.className.baseVal || '';
                            
                        if (classValue) {
                            const classes = classValue.split(' ')
                                .filter(c => c && !c.includes(' '))
                                .slice(0, 2);
                            if (classes.length) {
                                selector += '.' + classes.join('.');
                            }
                        }
                    }
                    
                    // Add nth-child if needed for uniqueness
                    const parent = current.parentElement;
                    if (parent) {
                        const siblings = Array.from(parent.children);
                        const index = siblings.indexOf(current);
                        if (siblings.filter(s => s.nodeName === current.nodeName).length > 1) {
                            selector += `:nth-child(${index + 1})`;
                        }
                    }
                    
                    path.unshift(selector);
                    current = current.parentElement;
                    
                    // Limit depth
                    if (path.length >= 5) break;
                }
                
                return path.join(' > ');
            }
            
            // Helper: Generate XPath
            function getXPath(el) {
                if (el.id) return `//*[@id="${el.id}"]`;
                
                const path = [];
                let current = el;
                
                while (current && current.nodeType === Node.ELEMENT_NODE) {
                    let index = 0;
                    let sibling = current.previousSibling;
                    
                    while (sibling) {
                        if (sibling.nodeType === Node.ELEMENT_NODE && 
                            sibling.nodeName === current.nodeName) {
                            index++;
                        }
                        sibling = sibling.previousSibling;
                    }
                    
                    const tagName = current.nodeName.toLowerCase();
                    const pathIndex = index > 0 ? `[${index + 1}]` : '';
                    path.unshift(`${tagName}${pathIndex}`);
                    
                    current = current.parentElement;
                    if (path.length >= 5) break;
                }
                
                return '//' + path.join('/');
            }
            
            // Main extraction logic
            const elements = [];
            const standardSelectors = 'a, button, input, select, textarea, [role="button"], [role="link"], [role="textbox"]';
            
            // Get all elements on page
            const allElements = document.querySelectorAll('*');
            
            allElements.forEach((el, index) => {
                // Check if element is interactive
                const isStandard = el.matches(standardSelectors);
                const hasClickHandler = el.onclick !== null;
                const hasPointerCursor = window.getComputedStyle(el).cursor === 'pointer';
                const hasTabIndex = el.tabIndex >= 0;
                const hasRole = el.getAttribute('role');
                
                // Check for React/Vue handlers
                const hasReactHandler = Object.keys(el).some(key => 
                    key.startsWith('__react') || key.startsWith('__vue')
                );
                
                const isInteractive = isStandard || 
                                     hasClickHandler || 
                                     hasPointerCursor || 
                                     hasTabIndex ||
                                     hasReactHandler;
                
                if (isInteractive && isVisible(el)) {
                    const rect = el.getBoundingClientRect();
                    
                    elements.push({
                        index: index,
                        tag: el.tagName.toLowerCase(),
                        type: el.type || el.tagName.toLowerCase(),
                        label: getLabel(el),
                        selector: getCssSelector(el),
                        xpath: getXPath(el),
                        attributes: {
                            id: el.id || '',
                            name: el.getAttribute('name') || '',
                            class: typeof el.className === 'string' ? el.className : (el.className?.baseVal || ''),
                            href: el.href || '',
                            value: el.value || '',
                            role: hasRole || ''
                        },
                        position: {
                            x: rect.x,
                            y: rect.y,
                            width: rect.width,
                            height: rect.height
                        },
                        is_visible: true,
                        context: getContext(el)
                    });
                }
            });
            
            return elements;
        }
        """
    
    async def extract(self, page: Page) -> Dict[str, InteractiveElement]:
        """
        Extract all interactive elements from the page.
        
        Args:
            page: Playwright Page object
            
        Returns:
            Dict mapping element IDs to InteractiveElement objects (for O(1) lookup)
        """
        # Execute extraction script
        raw_elements = await page.evaluate(self.extraction_script)
        
        # Convert to dict of InteractiveElement objects with unique IDs
        elements_dict = {}
        for elem_data in raw_elements:
            # Generate unique ID
            unique_id = self._generate_id(elem_data)
            
            element = InteractiveElement(
                id=unique_id,
                type=elem_data['type'],
                label=elem_data['label'],
                selector=elem_data['selector'],
                xpath=elem_data['xpath'],
                attributes=elem_data['attributes'],
                position=elem_data['position'],
                is_visible=elem_data['is_visible'],
                context=elem_data.get('context')
            )
            elements_dict[unique_id] = element
        
        return elements_dict
    
    def _generate_id(self, elem_data: Dict) -> str:
        """Generate stable, unique ID for an element"""
        # Create hash from element properties
        id_string = f"{elem_data['selector']}_{elem_data['label']}_{elem_data['type']}"
        hash_obj = hashlib.md5(id_string.encode())
        short_hash = hash_obj.hexdigest()[:8]
        
        return f"elem_{short_hash}"
    
    async def to_json(self, elements: Union[Dict[str, InteractiveElement], List[InteractiveElement]]) -> str:
        """Convert elements to JSON format"""
        # Handle both dict and list
        elem_list = list(elements.values()) if isinstance(elements, dict) else elements
        return json.dumps([e.to_dict() for e in elem_list], indent=2)
    
    async def to_yaml(self, elements: Union[Dict[str, InteractiveElement], List[InteractiveElement]]) -> str:
        """Convert elements to YAML-like format"""
        # Handle both dict and list
        elem_list = list(elements.values()) if isinstance(elements, dict) else elements
        
        lines = ["interactive_elements:"]
        
        for elem in elem_list:
            lines.append(f"  - id: {elem.id}")
            lines.append(f"    type: {elem.type}")
            lines.append(f"    label: \"{elem.label}\"")
            lines.append(f"    selector: \"{elem.selector}\"")
            if elem.context:
                lines.append(f"    context: \"{elem.context}\"")
            lines.append("")
        
        return "\n".join(lines)
    
    async def to_natural_language(self, elements: Union[Dict[str, InteractiveElement], List[InteractiveElement]]) -> str:
        """Convert elements to natural language description"""
        # Handle both dict and list
        elem_list = list(elements.values()) if isinstance(elements, dict) else elements
        
        # Group by type
        by_type = {}
        for elem in elem_list:
            elem_type = elem.type
            if elem_type not in by_type:
                by_type[elem_type] = []
            by_type[elem_type].append(elem)
        
        lines = [f"This page has {len(elem_list)} interactive elements:\n"]
        
        for elem_type, elems in by_type.items():
            lines.append(f"{elem_type.upper()}S ({len(elems)}):")
            for elem in elems[:10]:  # Limit to first 10 per type
                lines.append(f"  [{elem.id}] \"{elem.label}\"")
            if len(elems) > 10:
                lines.append(f"  ... and {len(elems) - 10} more")
            lines.append("")
        
        return "\n".join(lines)
    
    async def to_markdown(self, elements: Union[Dict[str, InteractiveElement], List[InteractiveElement]]) -> str:
        """Convert elements to markdown table"""
        # Handle both dict and list
        elem_list = list(elements.values()) if isinstance(elements, dict) else elements
        
        lines = [
            "| ID | Type | Label | Selector |",
            "|----|------|-------|----------|"
        ]
        
        for elem in elem_list[:50]:  # Limit to 50 for readability
            label = elem.label[:30] + "..." if len(elem.label) > 30 else elem.label
            selector = elem.selector[:40] + "..." if len(elem.selector) > 40 else elem.selector
            lines.append(f"| {elem.id} | {elem.type} | {label} | {selector} |")
        
        if len(elem_list) > 50:
            lines.append(f"\n*... and {len(elem_list) - 50} more elements*")
        
        return "\n".join(lines)
