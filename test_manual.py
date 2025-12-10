#!/usr/bin/env python
"""
Manual test script for CompanyNameAnalyzer.

This script tests the CompanyNameAnalyzer with real Azure OpenAI API calls.

Usage:
    python test_manual.py

Requirements:
    - Set environment variables:
      - AZURE_OPENAI_ENDPOINT
      - AZURE_OPENAI_API_KEY
      - AZURE_OPENAI_DEPLOYMENT
      - AZURE_API_VERSION (optional)
"""

import os
import sys
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from utils.ai_analysis import CompanyNameAnalyzer, AnalyzerUnavailable


def test_basic_extraction():
    """Test basic company extraction."""
    print("\n" + "="*70)
    print("TEST 1: Basic Company Extraction")
    print("="*70)
    
    try:
        analyzer = CompanyNameAnalyzer()
        print("✅ CompanyNameAnalyzer initialized successfully\n")
        
        test_articles = [
            {
                "title": "Tech News 1",
                "content": """
                Google announced today that it will integrate AI capabilities into all 
                its product lines. The announcement was made during Google's annual 
                developer conference in San Francisco.
                """
            },
            {
                "title": "Business News",
                "content": """
                Microsoft Corporation and Amazon Web Services announced a strategic 
                partnership to provide integrated cloud solutions. Both companies will 
                leverage their technologies to serve enterprise customers globally.
                """
            },
            {
                "title": "Startup News",
                "content": """
                Provenance AI, a leading artificial intelligence startup, has secured 
                $50 million in Series B funding. The company plans to use the funds to 
                expand its engineering team and accelerate product development.
                """
            }
        ]
        
        for article in test_articles:
            print(f"📄 Article: {article['title']}")
            print(f"   Content: {article['content'][:80]}...")
            
            try:
                companies = analyzer.extract_companies(article['content'])
                print(f"   ✅ Extracted companies: {companies}\n")
            except Exception as e:
                print(f"   ❌ Error: {e}\n")
    
    except AnalyzerUnavailable as e:
        print(f"❌ Failed to initialize analyzer: {e}")
        print("\nPlease ensure the following environment variables are set:")
        print("  - AZURE_OPENAI_ENDPOINT")
        print("  - AZURE_OPENAI_API_KEY")
        print("  - AZURE_OPENAI_DEPLOYMENT")
        return False
    
    return True


def test_edge_cases():
    """Test edge cases."""
    print("\n" + "="*70)
    print("TEST 2: Edge Cases")
    print("="*70)
    
    try:
        analyzer = CompanyNameAnalyzer(max_chars=500)
        
        # Test 1: Empty content
        print("\n1️⃣ Empty content:")
        result = analyzer.extract_companies("")
        print(f"   Result: {result}")
        print(f"   {'✅ PASS' if result == [] else '❌ FAIL'}")
        
        # Test 2: Very short content
        print("\n2️⃣ Very short content:")
        result = analyzer.extract_companies("Apple is great.")
        print(f"   Result: {result}")
        print(f"   {'✅ PASS' if isinstance(result, list) else '❌ FAIL'}")
        
        # Test 3: No company mentioned
        print("\n3️⃣ No company mentioned:")
        result = analyzer.extract_companies("The weather is nice today.")
        print(f"   Result: {result}")
        print(f"   {'✅ PASS' if isinstance(result, list) else '❌ FAIL'}")
        
        # Test 4: Multiple companies
        print("\n4️⃣ Multiple companies:")
        content = """
        Apple, Google, Microsoft, and Amazon are the four largest tech companies 
        in the world. They compete in cloud computing, AI, and other areas.
        """
        result = analyzer.extract_companies(content)
        print(f"   Result: {result}")
        print(f"   {'✅ PASS' if len(result) > 0 else '❌ FAIL'}")
        
    except Exception as e:
        print(f"❌ Error during edge case testing: {e}")
        return False
    
    return True


def test_configuration():
    """Test configuration and environment variables."""
    print("\n" + "="*70)
    print("TEST 3: Configuration Check")
    print("="*70)
    
    config = {
        'AZURE_OPENAI_ENDPOINT': os.getenv('AZURE_OPENAI_ENDPOINT'),
        'AZURE_OPENAI_API_KEY': os.getenv('AZURE_OPENAI_API_KEY'),
        'AZURE_OPENAI_DEPLOYMENT': os.getenv('AZURE_OPENAI_DEPLOYMENT'),
        'AZURE_API_VERSION': os.getenv('AZURE_API_VERSION', '2025-01-01-preview'),
    }
    
    print("\nEnvironment Configuration:")
    for key, value in config.items():
        if value:
            masked_value = value[:10] + "***" if len(value) > 10 else "***"
            print(f"  ✅ {key}: {masked_value}")
        else:
            print(f"  ❌ {key}: NOT SET")
    
    # Check if all required variables are set
    required_vars = ['AZURE_OPENAI_ENDPOINT', 'AZURE_OPENAI_API_KEY', 'AZURE_OPENAI_DEPLOYMENT']
    all_set = all(config[var] for var in required_vars)
    
    if all_set:
        print("\n✅ All required configuration variables are set!")
        return True
    else:
        print("\n❌ Some required configuration variables are missing!")
        return False


def main():
    """Run all tests."""
    print("\n")
    print("╔" + "="*68 + "╗")
    print("║" + " "*68 + "║")
    print("║" + "  CompanyNameAnalyzer Test Suite".center(68) + "║")
    print("║" + " "*68 + "║")
    print("╚" + "="*68 + "╝")
    
    results = []
    
    # Run configuration test
    results.append(("Configuration Check", test_configuration()))
    
    # Run basic extraction test
    results.append(("Basic Extraction", test_basic_extraction()))
    
    # Run edge cases test
    results.append(("Edge Cases", test_edge_cases()))
    
    # Print summary
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    
    for test_name, passed in results:
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"{test_name}: {status}")
    
    all_passed = all(result[1] for result in results)
    
    print("\n" + "="*70)
    if all_passed:
        print("✅ All tests passed!")
        return 0
    else:
        print("❌ Some tests failed!")
        return 1


if __name__ == '__main__':
    sys.exit(main())
