document.addEventListener('DOMContentLoaded', function () {
  const chartElement = document.getElementById('nepseIndexChart');
  if (!chartElement) return;

  const chartSection = document.getElementById('live-nepse-chart');
  const status = document.getElementById('nepseChartStatus');
  const periodButtons = chartSection.querySelectorAll('[data-chart-period]');
  const refreshInterval = 5 * 60 * 1000;
  let chart;
  let activeController;
  let activePeriod = '6m';
  let activeButton = chartSection.querySelector('[data-chart-period="6m"]');
  let chartPayload;
  let displayedPeriod;

  function setStatus(message, isError) {
    status.textContent = message;
    status.classList.toggle('text-danger', Boolean(isError));
    status.classList.toggle('text-muted', !isError);
  }

  function formatDate(timestamp) {
    return new Intl.DateTimeFormat('en', {
      timeZone: 'Asia/Kathmandu',
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    }).format(new Date(timestamp));
  }

  function formatNumber(value, digits) {
    return Number(value).toLocaleString('en-IN', {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
  }

  function updateMarketSnapshot(result) {
    const latestIndex = result.values.length - 1;
    const latestTimestamp = result.labels[latestIndex];
    const latestChange = result.changes[latestIndex];
    const latestPercentage = result.percentages[latestIndex];

    document.getElementById('nepseLatestValue').textContent =
      formatNumber(result.values[latestIndex], 2);
    document.getElementById('nepseLatestTimestamp').textContent =
      'As of ' + formatDate(latestTimestamp);
    document.getElementById('nepseLatestChange').textContent =
      latestChange === null ? 'Not provided' : formatNumber(latestChange, 2);
    document.getElementById('nepseLatestPercentage').textContent =
      latestPercentage === null ? 'Not provided' : formatNumber(latestPercentage, 2) + '%';
    document.getElementById('nepseLatestSource').textContent =
      'Source: ' + (result.sources[latestIndex] || result.provider);
    updateMarketTurnover(result, latestIndex);

    const changeElement = document.getElementById('nepseLatestChange');
    changeElement.classList.toggle('text-success', latestChange !== null && latestChange >= 0);
    changeElement.classList.toggle('text-danger', latestChange !== null && latestChange < 0);
    const percentageElement = document.getElementById('nepseLatestPercentage');
    percentageElement.classList.toggle('text-success', latestPercentage !== null && latestPercentage >= 0);
    percentageElement.classList.toggle('text-danger', latestPercentage !== null && latestPercentage < 0);
  }

  function updateMarketTurnover(result, latestIndex) {
    const turnoverElement = document.getElementById('nepseLatestTurnover');
    const turnoverSource = document.getElementById('nepseLatestTurnoverSource');
    const officialSummary = result.market_summary;
    const chartTurnover = latestIndex >= 0 ? result.turnovers[latestIndex] : null;
    const turnover = officialSummary && officialSummary.turnover !== null
      ? officialSummary.turnover
      : chartTurnover;

    if (turnover === null || turnover === undefined) {
      turnoverElement.textContent = 'Unavailable';
      turnoverSource.textContent = 'Official NEPSE turnover feed is not available';
      return;
    }

    turnoverElement.textContent = formatNumber(turnover, 0);
    if (officialSummary && officialSummary.turnover !== null) {
      turnoverSource.textContent =
        officialSummary.source + ' · ' + formatDate(officialSummary.date);
    } else {
      turnoverSource.textContent = 'Source: ' + (result.sources[latestIndex] || result.provider);
    }
  }

  async function loadChart(period, button) {
    if (!window.Chart) {
      setStatus('The chart library could not be loaded. Please refresh the page.', true);
      return;
    }

    if (activeController) activeController.abort();
    activeController = new AbortController();
    activePeriod = period;
    activeButton = button;
    periodButtons.forEach(function (item) {
      item.classList.toggle('active', item === button);
      item.setAttribute('aria-pressed', item === button ? 'true' : 'false');
    });
    setStatus('Loading NEPSE market history…', false);

    try {
      const response = await fetch(
        chartSection.dataset.apiUrl + '?period=' + encodeURIComponent(period),
        { headers: { Accept: 'application/json' }, signal: activeController.signal }
      );
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'The chart data is unavailable.');

      updateMarketTurnover(result, result.values.length - 1);
      if (!result.values.length) {
        if (chart && displayedPeriod !== period) {
          chart.destroy();
          chart = null;
          chartPayload = null;
          displayedPeriod = null;
        }
        document.getElementById('nepseLatestValue').textContent = 'Unavailable';
        document.getElementById('nepseLatestTimestamp').textContent = 'No sourced market points';
        document.getElementById('nepseLatestChange').textContent = '—';
        document.getElementById('nepseLatestPercentage').textContent = '—';
        document.getElementById('nepseLatestSource').textContent = 'Source not available';
        setStatus('NEPSE historical data is currently unavailable.', false);
        return;
      }
      updateMarketSnapshot(result);

      const firstClose = result.values[0];
      const lastClose = result.values[result.values.length - 1];
      const lineColor = lastClose >= firstClose ? '#188553' : '#d94841';

      chartPayload = result;
      displayedPeriod = period;
      if (chart) {
        chart.data.labels = result.labels;
        chart.data.datasets[0].data = result.values;
        chart.data.datasets[0].borderColor = lineColor;
        chart.data.datasets[0].backgroundColor = lineColor + '1a';
        chart.update();
      } else {
        chart = new Chart(chartElement, {
        type: 'line',
        data: {
          labels: result.labels,
          datasets: [{
            label: 'NEPSE Index',
            data: result.values,
            borderColor: lineColor,
            backgroundColor: lineColor + '1a',
            borderWidth: 2,
            fill: true,
            pointRadius: 0,
            pointHitRadius: 8,
            tension: 0.15,
          }],
        },
        options: {
          maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          plugins: {
            legend: { display: false },
            tooltip: {
              callbacks: {
                title: function (items) { return formatDate(items[0].label); },
                label: function (item) {
                  return 'NEPSE: ' + Number(item.raw).toLocaleString('en-IN', {
                    minimumFractionDigits: 2,
                    maximumFractionDigits: 2,
                  });
                },
                afterLabel: function (item) {
                  const index = item.dataIndex;
                  const details = [];
                  if (chartPayload.changes[index] !== null) {
                    details.push('Change: ' + Number(chartPayload.changes[index]).toLocaleString('en-IN', {
                      minimumFractionDigits: 2,
                      maximumFractionDigits: 2,
                    }));
                  }
                  if (chartPayload.percentages[index] !== null) {
                    details.push('Change %: ' + Number(chartPayload.percentages[index]).toFixed(2) + '%');
                  }
                  if (chartPayload.turnovers[index] !== null) {
                    details.push('Turnover: ' + Number(chartPayload.turnovers[index]).toLocaleString('en-IN'));
                  }
                  if (chartPayload.volumes[index] !== null) {
                    details.push('Volume: ' + Number(chartPayload.volumes[index]).toLocaleString('en-IN'));
                  }
                  if (chartPayload.transactions[index] !== null) {
                    details.push('Transactions: ' + Number(chartPayload.transactions[index]).toLocaleString('en-IN'));
                  }
                  if (chartPayload.sources[index]) {
                    details.push('Source: ' + chartPayload.sources[index]);
                  }
                  return details;
                },
              },
            },
          },
          scales: {
            x: {
              type: 'category',
              ticks: {
                maxTicksLimit: 8,
                callback: function (value) {
                  return formatDate(this.getLabelForValue(value));
                },
              },
              grid: { display: false },
            },
            y: {
              ticks: {
                callback: function (value) {
                  return Number(value).toLocaleString('en-IN');
                },
              },
            },
          },
        },
        });
      }

      const latestDate = formatDate(result.labels[result.labels.length - 1]);
      setStatus(
        result.provider + ' API · ' + result.values.length + ' data points · Latest: ' + latestDate,
        false
      );
    } catch (error) {
      if (error.name === 'AbortError') return;
      setStatus(
        chart
          ? 'Could not refresh NEPSE history. Showing the last loaded chart.'
          : 'Unable to load NEPSE chart history. Please try again later.',
        true
      );
    }
  }

  periodButtons.forEach(function (button) {
    button.addEventListener('click', function () {
      loadChart(button.dataset.chartPeriod, button);
    });
  });

  loadChart(activePeriod, activeButton);
  window.setInterval(function () {
    if (document.visibilityState === 'visible') {
      loadChart(activePeriod, activeButton);
    }
  }, refreshInterval);
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'visible') {
      loadChart(activePeriod, activeButton);
    }
  });
});
