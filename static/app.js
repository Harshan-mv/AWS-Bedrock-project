document.addEventListener('DOMContentLoaded', () => {
  const logInput = document.getElementById('logInput');
  const analyzeBtn = document.getElementById('analyzeBtn');
  const loading = document.getElementById('loading');
  const resultDiv = document.getElementById('result');
  const errorDiv = document.getElementById('error');

  const setLoading = (isLoading) => {
    loading.classList.toggle('hidden', !isLoading);
    analyzeBtn.disabled = isLoading;
  };

  const clearOutput = () => {
    resultDiv.classList.add('hidden');
    errorDiv.classList.add('hidden');
    document.getElementById('cause').textContent = '';
    document.getElementById('fix').textContent = '';
    document.getElementById('confidence').textContent = '';
    errorDiv.textContent = '';
  };

  analyzeBtn.addEventListener('click', async () => {
    clearOutput();
    const log = logInput.value.trim();
    if (!log) {
      errorDiv.textContent = 'Please paste a log before analyzing.';
      errorDiv.classList.remove('hidden');
      return;
    }
    setLoading(true);
    try {
      const response = await fetch('/api/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ log })
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || 'Analysis failed');
      }
      document.getElementById('cause').textContent = data.cause;
      document.getElementById('fix').textContent = data.fix;
      document.getElementById('confidence').textContent = data.confidence;
      resultDiv.classList.remove('hidden');
    } catch (err) {
      errorDiv.textContent = err.message;
      errorDiv.classList.remove('hidden');
    } finally {
      setLoading(false);
    }
  });
});
