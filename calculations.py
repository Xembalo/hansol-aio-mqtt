KWH_PER_MINUTE_TO_WATTS = 60_000


def kwh_per_minute_to_watts(value):
    return value * KWH_PER_MINUTE_TO_WATTS


def calculate_stats(first_reading, second_reading):
    battery1, pv11, pv21, demand1, feedin1, consumption1, temp1, err = first_reading
    battery2, pv12, pv22, demand2, feedin2, consumption2, temp2 = second_reading

    batteryavg = (battery1 + battery2) / 2
    tempavg = (temp1 + temp2) / 2
    pv1avg = ((pv11 + pv12) / 2000) / 60
    pv2avg = ((pv21 + pv22) / 2000) / 60
    demandgridavg = ((demand1 + demand2) / 2000) / 60
    feedingridavg = ((feedin1 + feedin2) / 2000) / 60
    consumptionavg = ((consumption1 + consumption2) / 2000) / 60

    if pv1avg + pv2avg + demandgridavg > feedingridavg + consumptionavg:
        demandbatteryavg = 0
        feedinbatteryavg = (
            pv1avg + pv2avg + demandgridavg - feedingridavg - consumptionavg
        )
    else:
        feedinbatteryavg = 0
        demandbatteryavg = (
            consumptionavg + feedingridavg - pv1avg - pv2avg - demandgridavg
        )

    return (
        batteryavg,
        pv1avg,
        pv2avg,
        demandgridavg,
        feedingridavg,
        consumptionavg,
        tempavg,
        feedinbatteryavg,
        demandbatteryavg,
        err,
    )
