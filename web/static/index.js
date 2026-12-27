const TEXT_COLOR = '#FCFCF3';
const FONT_FAMILY = "'Segoe UI', Tahoma, Geneva, Verdana, sans-serif";

function initialiseChart(id, colour, title) {
    // init chart
    const canvas = document.getElementById(id);
    const ctx = canvas.getContext("2d");

    // shared axis styling
    const axisBase = {
        grid: { display: false },
        border: { color: TEXT_COLOR },
        ticks: { color: TEXT_COLOR },
    };

    const chart = new Chart(ctx, {
        type: "line",
        data: {
            datasets: [{
                data: [],
                fill: true,
                borderColor: colour,
                tension: 0.1,
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                x: {
                    ...axisBase,
                    type: "time",
                    offset: true,
                    time: {
                        tooltipFormat: "dd/MM/yyyy HH:mm",
                        displayFormats: {
                            minute: "HH:mm",
                            hour: "dd/MM HH:mm",
                            day: "dd/MM/yyyy",
                            month: "MMM yyyy",
                        },
                    },
                    ticks: {
                        ...axisBase.ticks,
                        autoSkip: true,
                        maxTicksLimit: 6,
                        autoSkipPadding: 30,
                        maxRotation: 0,
                    },
                },
                y: {
                    ...axisBase,
                    min: 0,
                    max: 100,
                    title: {
                        display: true,
                        text: title,
                        color: TEXT_COLOR,
                        font: { family: FONT_FAMILY, size: 15 },
                    },
                },
            },
            plugins: {
                legend: { display: false },
                decimation: {
                    enabled: true,
                    algorithm: "min-max",
                    samples: 50,
                },
            },
        },
    });

    return chart;
}

// initialise charts
const soilMoistureChart = initialiseChart("soilMoistureChart", "#C9A66B", "Soil Moisture / %")
const temperatureChart = initialiseChart("temperatureChart", "#FF9F45", "Temperature / °C")
const humidityChart = initialiseChart("humidityChart", "#5AA9FF", "Humidity / %")

// load in stats and change based on data
const soilMoistureText = document.getElementById("soilMoisture");
const temperatureText = document.getElementById("temperature")
const humidityText = document.getElementById("humidity")

const lastWatered = document.getElementById("water");
const countdown = document.getElementById("countdown")

// poll every 10s for new data
const interval = 1 * 60 * 1000
let dataRange = 12 * 60 * 60;
let nextPollTime = Date.now();

let intervalCountdownId;
let intervalLoopId;

// get data range
const dataRangeSelect = document.getElementById("data-range");

dataRangeSelect.addEventListener('change', () => {
    dataRange = dataRangeSelect.value * 60 * 60;
    // reset
    clearInterval(intervalLoopId);
    getData();
    intervalId = setInterval(getData, interval)
})

// grab data from source and update charts
const getData = () => {
    nextPollTime = Date.now() + interval;

    // clear any existing countdown first
    if (intervalCountdownId) clearInterval(intervalCountdownId);

    // start countdown display
    intervalCountdownId = setInterval(() => {
        const now = Date.now();
        let timeLeftMs = nextPollTime - now;

        if (timeLeftMs <= 0) {
            countdown.innerHTML = "Time to next refresh: 00:00";
            return;
        }

        const timeLeftS = Math.floor(timeLeftMs / 1000);
        const minutes = Math.floor(timeLeftS / 60).toString().padStart(2, '0');
        const seconds = (timeLeftS % 60).toString().padStart(2, '0');
        countdown.innerHTML = `Time to next refresh: ${minutes}:${seconds}`;
    }, 1000);

    // get data since the range
    fetch(`/reading?since=${dataRange}`)
        .then(response => response.json())
        .then(readings => {
            let labels = [];
            let moistureData = [];
            let temperatureData = [];
            let humidityData = [];

            for (let i = 0; i < readings.length; i++) {
                const reading = readings[i];

                moistureData.push(reading["soil_moisture"]);
                temperatureData.push(reading["temperature"]);
                humidityData.push(reading["humidity"])

                const time_ms = reading["time"] * 1000;
                labels.push(time_ms)
            }
            
            // update charts
            soilMoistureChart.data.labels = labels;
            temperatureChart.data.labels = labels;
            humidityChart.data.labels = labels;

            soilMoistureChart.data.datasets[0].data = moistureData;
            temperatureChart.data.datasets[0].data = temperatureData;
            humidityChart.data.datasets[0].data = humidityData;
            
            console.info("Refreshed readings from server: updating graph with results.")
            
            soilMoistureChart.update();
            temperatureChart.update();
            humidityChart.update();

            const last_reading = readings[readings.length - 1]
            soilMoistureText.innerHTML = `${last_reading["soil_moisture"].toFixed(2)} %`
            temperatureText.innerHTML = `${last_reading["temperature"].toFixed(2)} °C`
            humidityText.innerHTML = `${last_reading["humidity"].toFixed(2)} %`
        })
        .catch(err => console.error(`Error occured when polling data: ${err}`));

    // get last watered
    fetch("/water")
        .then(response => response.json())
        .then(data => {
            const lastWateredMs = data["last_watered"] * 1000
            const date = new Date(lastWateredMs)
            const day = date.getDate();
            const month = String(date.getMonth() + 1).padStart(2, '0');
            const year = String(date.getFullYear()).slice(2,4)
            const hours = String(date.getHours()).padStart(2, '0');
            const minutes = String(date.getMinutes()).padStart(2, '0');
            lastWatered.innerHTML = `${day}/${month}/${year} ${hours}:${minutes}`
            console.info("Refreshed last watered from server")
        })
        .catch(err => console.error(`Error occured when polling data: ${err}`));
};

getData();
intervalLoopId = setInterval(getData, interval)

// water enable/disable logic
const waterToggle = document.getElementById("watering-toggle")
let waterEnabled = true;

// get watering initial state & set toggle
function getWaterState() {
    fetch("/water/allowed")
        .then(r => r.json())
        .then(data => {
            waterEnabled = data["enabled"];
            waterToggle.checked = waterEnabled;
        })
}

// watering toggle options
function disableWater() {
    fetch("/water/off", {
        method: "POST"
    }).then(res => {
        if (!res.ok) throw new Error("Request failed");
    })
    .catch(err => console.error(err));
}

function enableWater() {
    fetch("/water/on", {
        method: "POST"
    }).then(res => {
        if (!res.ok) throw new Error("Request failed");
    })
    .catch(err => console.error(err));
}

if (waterToggle !== null) {

    getWaterState();
    setInterval(getWaterState, 2000);

    waterToggle.addEventListener('change', (event) => {
    if (event.target.checked) {
        console.log('Watering enabled');
        enableWater();
    } else {
        console.log('Watering disabled');
        disableWater();
    }
  });
}