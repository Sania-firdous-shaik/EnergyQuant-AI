# Data dictionary

The timestamp is the start of the delivery interval in UTC. CSV requires an ISO-8601 timestamp with an offset or Z. SMARD supplies German local time. The adapter infers the repeated autumn hour from its ordered occurrences and rejects nonexistent local timestamps. Hourly models use a regular UTC grid and compute calendar variables in Europe/Berlin.

| Field | Unit | Bundled source and scope |
| --- | --- | --- |
| price | EUR/MWh | DE-LU day-ahead delivery price, OPSD/ENTSO-E |
| demand | MW | DE-LU realized electricity load, OPSD/ENTSO-E |
| wind | MW | DE-LU summed onshore and offshore generation, OPSD/ENTSO-E |
| solar | MW | DE-LU realized solar generation, OPSD/ENTSO-E |
| generation | MW | Optional normalized user upload, absent in bundled sample |
| temperature | °C | Open-Meteo hourly 2 m point reanalysis |
| humidity | % | Open-Meteo hourly 2 m relative humidity |
| precipitation | mm | Open-Meteo hourly precipitation |
| wind_speed | m/s | Open-Meteo hourly 10 m wind speed |
| wind_direction | degrees | Open-Meteo hourly direction |
| radiation | W/m² | Open-Meteo shortwave radiation |

Normalization flags Tukey outer-fence events, keeps negative prices and valid spikes, removes exact duplicates and rejects conflicts. Missing intervals remain null. The gaps and missing field values are surfaced in quality reports. The weather point is a regional proxy rather than a system-wide weighted average. Imported market and reanalysis fields retain their source classifications.
