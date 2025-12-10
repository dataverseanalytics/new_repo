"""
Test suite for the CompanyNameAnalyzer using Azure OpenAI.

Run tests with:
    python test_ai_analysis.py
    
Or with pytest:
    pytest test_ai_analysis.py -v
"""

import os
import json
import unittest
from unittest.mock import Mock, patch, MagicMock
from utils.ai_analysis import CompanyNameAnalyzer, AnalyzerUnavailable


class TestCompanyNameAnalyzer(unittest.TestCase):
    """Test cases for CompanyNameAnalyzer class."""

    def setUp(self):
        """Set up test fixtures."""
        # Mock environment variables
        self.env_patcher = patch.dict(os.environ, {
            'AZURE_OPENAI_ENDPOINT': 'https://test.openai.azure.com/',
            'AZURE_OPENAI_API_KEY': 'test-key-12345',
            'AZURE_API_VERSION': '2025-01-01-preview',
            'AZURE_OPENAI_DEPLOYMENT': 'gpt-4o-mini'
        })
        self.env_patcher.start()

    def tearDown(self):
        """Clean up after tests."""
        self.env_patcher.stop()

    @patch('utils.ai_analysis.AzureOpenAI')
    def test_initialization_success(self, mock_azure_openai):
        """Test successful initialization of CompanyNameAnalyzer."""
        mock_client = MagicMock()
        mock_azure_openai.return_value = mock_client
        
        analyzer = CompanyNameAnalyzer()
        
        self.assertIsNotNone(analyzer)
        self.assertEqual(analyzer._model, 'gpt-4o-mini')
        self.assertEqual(analyzer._max_chars, 4000)
        mock_azure_openai.assert_called_once()

    @patch('utils.ai_analysis.AzureOpenAI', None)
    def test_initialization_missing_openai(self):
        """Test initialization fails when AzureOpenAI is not available."""
        with self.assertRaises(AnalyzerUnavailable):
            CompanyNameAnalyzer()

    def test_initialization_missing_endpoint(self):
        """Test initialization fails when AZURE_OPENAI_ENDPOINT is missing."""
        with patch.dict(os.environ, {'AZURE_OPENAI_ENDPOINT': ''}, clear=False):
            with self.assertRaises(AnalyzerUnavailable) as context:
                CompanyNameAnalyzer()
            self.assertIn("AZURE_OPENAI_ENDPOINT", str(context.exception))

    def test_initialization_missing_api_key(self):
        """Test initialization fails when AZURE_OPENAI_API_KEY is missing."""
        with patch.dict(os.environ, {'AZURE_OPENAI_API_KEY': ''}, clear=False):
            with self.assertRaises(AnalyzerUnavailable) as context:
                CompanyNameAnalyzer()
            self.assertIn("AZURE_OPENAI_API_KEY", str(context.exception))

    @patch('utils.ai_analysis.AzureOpenAI')
    def test_extract_companies_empty_content(self, mock_azure_openai):
        """Test extract_companies with empty content."""
        mock_client = MagicMock()
        mock_azure_openai.return_value = mock_client
        
        analyzer = CompanyNameAnalyzer()
        result = analyzer.extract_companies("")
        
        self.assertEqual(result, [])

    @patch('utils.ai_analysis.AzureOpenAI')
    def test_extract_companies_success(self, mock_azure_openai):
        """Test successful company extraction."""
        # Create mock response
        mock_message = Mock()
        mock_message.content = '{"companies": ["Google Inc", "Microsoft Corp"]}'
        
        mock_choice = Mock()
        mock_choice.message = mock_message
        
        mock_response = Mock()
        mock_response.choices = [mock_choice]
        
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_azure_openai.return_value = mock_client
        
        analyzer = CompanyNameAnalyzer()
        
        test_content = """
        Google Inc announced new AI features today. The company is expanding its operations
        globally and partnering with Microsoft Corp for cloud integration.
        """
        
        result = analyzer.extract_companies(test_content)
        
        self.assertEqual(len(result), 2)
        self.assertIn("Google Inc", result)
        self.assertIn("Microsoft Corp", result)

    @patch('utils.ai_analysis.AzureOpenAI')
    def test_extract_companies_with_markdown_json(self, mock_azure_openai):
        """Test extraction when response contains markdown code blocks."""
        # Create mock response with markdown code blocks
        mock_message = Mock()
        mock_message.content = '```json\n{"companies": ["Apple Inc"]}\n```'
        
        mock_choice = Mock()
        mock_choice.message = mock_message
        
        mock_response = Mock()
        mock_response.choices = [mock_choice]
        
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_azure_openai.return_value = mock_client
        
        analyzer = CompanyNameAnalyzer()
        result = analyzer.extract_companies("Apple Inc is a technology company")
        
        self.assertEqual(result, ["Apple Inc"])

    @patch('utils.ai_analysis.AzureOpenAI')
    def test_extract_companies_invalid_json(self, mock_azure_openai):
        """Test extraction with invalid JSON response."""
        mock_message = Mock()
        mock_message.content = 'This is not valid JSON'
        
        mock_choice = Mock()
        mock_choice.message = mock_message
        
        mock_response = Mock()
        mock_response.choices = [mock_choice]
        
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_azure_openai.return_value = mock_client
        
        analyzer = CompanyNameAnalyzer()
        result = analyzer.extract_companies("Some company content")
        
        self.assertEqual(result, [])

    @patch('utils.ai_analysis.AzureOpenAI')
    def test_extract_companies_duplicate_removal(self, mock_azure_openai):
        """Test that duplicate company names are removed."""
        mock_message = Mock()
        mock_message.content = '{"companies": ["Google", "google", "GOOGLE"]}'
        
        mock_choice = Mock()
        mock_choice.message = mock_message
        
        mock_response = Mock()
        mock_response.choices = [mock_choice]
        
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_azure_openai.return_value = mock_client
        
        analyzer = CompanyNameAnalyzer()
        result = analyzer.extract_companies("Google is a company")
        
        # Should only have one entry (case-insensitive deduplication)
        self.assertEqual(len(result), 1)

    @patch('utils.ai_analysis.AzureOpenAI')
    def test_extract_companies_content_truncation(self, mock_azure_openai):
        """Test that content is truncated to max_chars."""
        mock_message = Mock()
        mock_message.content = '{"companies": ["Test Company"]}'
        
        mock_choice = Mock()
        mock_choice.message = mock_message
        
        mock_response = Mock()
        mock_response.choices = [mock_choice]
        
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_azure_openai.return_value = mock_client
        
        analyzer = CompanyNameAnalyzer(max_chars=100)
        
        # Create content longer than max_chars
        long_content = "A" * 200
        result = analyzer.extract_companies(long_content)
        
        # Verify the API was called
        mock_client.chat.completions.create.assert_called_once()
        call_args = mock_client.chat.completions.create.call_args
        
        # Check that truncated content was passed (article content should be <= max_chars)
        messages = call_args[1]['messages']
        user_message = next(m for m in messages if m['role'] == 'user')
        # The article content in the message should be truncated to max_chars
        self.assertIn("Article:", user_message['content'])
        article_part = user_message['content'].split("Article:\n")[1]
        self.assertLessEqual(len(article_part.strip()), 100)

    @patch('utils.ai_analysis.AzureOpenAI')
    def test_context_manager(self, mock_azure_openai):
        """Test using CompanyNameAnalyzer as context manager."""
        mock_client = MagicMock()
        mock_azure_openai.return_value = mock_client
        
        with CompanyNameAnalyzer() as analyzer:
            self.assertIsNotNone(analyzer)
        
        # No exception should be raised


class TestCompanyNameAnalyzerIntegration(unittest.TestCase):
    """Integration tests (requires real Azure OpenAI credentials)."""

    def setUp(self):
        """Check if Azure OpenAI credentials are available."""
        self.has_credentials = all([
            os.getenv('AZURE_OPENAI_ENDPOINT'),
            os.getenv('AZURE_OPENAI_API_KEY'),
            os.getenv('AZURE_OPENAI_DEPLOYMENT')
        ])

    def test_real_extraction(self):
        """Test with real Azure OpenAI API (requires credentials)."""
        if not self.has_credentials:
            self.skipTest("Azure OpenAI credentials not configured")
        
        try:
            analyzer = CompanyNameAnalyzer()
            
            test_content = """
            Microsoft Corporation announced today that it will expand its Azure cloud 
            services across Europe. The move is part of Microsoft's strategic partnership 
            with Amazon Web Services to provide integrated cloud solutions.
            """
            
            result = analyzer.extract_companies(test_content)
            
            # Should extract at least one company
            self.assertGreater(len(result), 0)
            self.assertTrue(any('Microsoft' in r for r in result))
            
        except AnalyzerUnavailable:
            self.skipTest("Azure OpenAI not properly configured")


if __name__ == '__main__':
    print("\n" + "="*70)
    print("Running CompanyNameAnalyzer Tests")
    print("="*70)
    
    # Run unit tests
    unittest.main(verbosity=2)
