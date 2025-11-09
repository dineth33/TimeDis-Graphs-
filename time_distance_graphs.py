import pandas as pd
import streamlit as st
from math import cos, sqrt
import numpy as np
import plotly.graph_objects as go

# route travel time calculation---------------------------------------------------------------------------
# Application building
# title the application
#firsttitle, secondtitle = st.columns(2)
st.title('Time Distance Graphs for Daily Bus Trips')

## main inputs
uploaded_file = st.file_uploader(label='Please upload the Cleaned txt file')
route_numbers = pd.read_csv('route_numbers.csv')
route_numbers = route_numbers.set_index('Device_ID')
route_directions = pd.read_csv('route_directions.csv')
route_directions_to_select = route_directions.set_index('Main direction ')

firstcol, secondcol, thirdcol = st.columns(3)
# date selection
date = firstcol.date_input('Select the Date')
date = date.day
# route selection
selected_route = secondcol.selectbox('Select the bus route', route_directions.loc[:, 'Main direction '].to_list())
selected_direction = thirdcol.selectbox('Select the direction',
                                        route_directions_to_select.loc[selected_route, ['Main', 'Other']].to_list())
other_direction = route_directions_to_select.loc[selected_route, 'Other']

route_deviceids = route_numbers[route_numbers['Route '] == route_directions_to_select.loc[selected_route, 'Route No']]
gps_ids_list = route_deviceids.index.tolist()

# route start and end points latitudes and longitudes
start_point_lat = route_directions_to_select.loc[selected_route, 'Kandy latitude']
start_point_long = route_directions_to_select.loc[selected_route, 'Kandy longitude']
end_point_lat = route_directions_to_select.loc[selected_route, 'Other latitude']
end_point_long = route_directions_to_select.loc[selected_route, 'Other longitude']

kandy_dis = 150
other_dis = 150
max_GPS_c = 500
min_GPS_c = 160
route_max_travel_time = 100

# small fun to calculate the starightlits distance, soruce: STACKOVERFLOW
def qick_distance(Lat1, Long1, Lat2, Long2):
    """small fun to calculate the straight line distance"""
    x = Lat2 - Lat1
    y = (Long2 - Long1) * cos((Lat2 + Lat1) * 0.00872664626)
    return 111.319 * sqrt(x * x + y * y) * 1000

# fun to select the bus and day from the dataset
def device_and_day_select(dataset, deviceid, day):
    selected_data = dataset[(dataset['time_day'] == day) & (dataset['deviceid'] == deviceid)].reset_index(
        drop=True)  # filter for the device id and day
    return selected_data

# fun to identify the possible trips from both ends
def trip_capturing(bus_data, kandy_distance=kandy_dis, other_distance=other_dis, stop_time=1, minimum_zeros=1):
    """capture the possible trip starts and ends based on 0 speeds time gap, distance from ends"""

    trip_capturing_dframe = pd.DataFrame()
    row_num = 0

    for i in range(len(bus_data.index)):
        row_num = row_num
        if bus_data.loc[row_num, 'speed'] == 0:
            zero_list = np.array([])
            for j in range(1000):
                speed_value = bus_data.loc[row_num, 'speed']
                zero_list = np.append(zero_list, [speed_value])
                non_zero_check = np.sum(zero_list > 0)
                if non_zero_check == 1 or row_num == len(bus_data.index) - 1:
                    #                         print(zero_list)
                    if len(zero_list) > minimum_zeros:
                        stop_location_distance_from_1 = qick_distance(bus_data.loc[row_num - 1, 'latitude'],
                                                                      bus_data.loc[row_num - 1, 'longitude'],
                                                                      start_point_lat, start_point_long)
                        stop_location_distance_from_2 = qick_distance(bus_data.loc[row_num - 1, 'latitude'],
                                                                      bus_data.loc[row_num - 1, 'longitude'],
                                                                      end_point_lat, end_point_long)

                        if stop_location_distance_from_1 < kandy_distance or stop_location_distance_from_2 < other_distance:
                            stopped_time = bus_data.loc[row_num, 'devicetime'] - bus_data.loc[
                                row_num - (len(zero_list) - 1), 'devicetime']
                            stopped_time = stopped_time.total_seconds()

                            if stopped_time > stop_time:
                                trip_capturing_dframe.loc[row_num - (len(zero_list) - 1), 'speed'] = bus_data.loc[
                                    row_num - (len(zero_list) - 1), 'speed']
                                trip_capturing_dframe.loc[row_num, 'speed'] = bus_data.loc[i, 'speed']

                                trip_capturing_dframe.loc[row_num - (len(zero_list) - 1), 'end_time'] = bus_data.loc[
                                    row_num - (len(zero_list) - 1), 'devicetime']
                                trip_capturing_dframe.loc[row_num - (len(zero_list) - 1), 'end_lat'] = bus_data.loc[
                                    row_num - (len(zero_list) - 1), 'latitude']
                                trip_capturing_dframe.loc[row_num - (len(zero_list) - 1), 'end_long'] = bus_data.loc[
                                    row_num - (len(zero_list) - 1), 'longitude']

                                trip_capturing_dframe.loc[row_num, 'start_time'] = bus_data.loc[row_num, 'devicetime']
                                trip_capturing_dframe.loc[row_num, 'start_lat'] = bus_data.loc[row_num, 'latitude']
                                trip_capturing_dframe.loc[row_num, 'start_long'] = bus_data.loc[row_num, 'longitude']

                    break
                else:
                    row_num = row_num + 1
        row_num = row_num + 1
        if row_num > len(bus_data.index) - 1:
            break

    trip_capturing_dframe.reset_index(inplace=True)
    return trip_capturing_dframe

## identification of reliable trips
def reliable_trips(captured_trips, min_GPS_count=min_GPS_c, max_GPS_count=max_GPS_c):
    """filter the captured trips to remove the non trip starts and ends at the trip ends, by considering the no of gps points"""

    trip_rows = np.array([])  ## take the indexes to an array
    gps_data_count = 0

    for i, column in captured_trips.iterrows():  ## iterate over the the captured_trips_df

        if i + 1 < len(captured_trips.index):  ##

            gps_data_count = captured_trips.loc[i + 1, 'index'] - captured_trips.loc[i, 'index']

            if max_GPS_count > gps_data_count > min_GPS_count:  ## measure the reliability

                trip_rows = np.append(trip_rows, [i, i + 1])

    trip_rows = trip_rows.astype(np.int32)
    actul_captured_trips = captured_trips.loc[trip_rows, :]
    actul_captured_trips.reset_index(drop=True, inplace=True)

    return actul_captured_trips

# final output of the made trips
def actual_trips_summary(actul_captured_trips):
    """take the actual trips dataframe to the standard and create the summary table as the final output"""

    ## identifying the trip start location (Whether Kandy or Other)
    actul_captured_trips_from_both = actul_captured_trips.dropna(
        subset=['start_time'])  ## take only the trip start info

    kandy_trip_rows = np.array([])  ## store the indexes for trips started from Kandy
    other_trip_rows = np.array([])  ## vice versa

    for i, rows in actul_captured_trips_from_both.iterrows():  ## measure the distance from kandy and determine the start locatioon
        distance_from_stand_1 = qick_distance(actul_captured_trips_from_both.loc[i, 'start_lat'],
                                              actul_captured_trips_from_both.loc[i, 'start_long'], start_point_lat,
                                              start_point_long)

        if distance_from_stand_1 < 1500:
            kandy_trip_rows = np.append(kandy_trip_rows, [i])
        else:
            other_trip_rows = np.append(other_trip_rows, [i])

    kandy_trip_rows = kandy_trip_rows.astype(np.int32)  ## turn the collected from float to int
    other_trip_rows = other_trip_rows.astype(np.int32)

    kandy_trips_summary = pd.DataFrame(columns=['device_id', 'trip_start_time', 'trip_end_time',
                                                'trip_start_lat', 'trip_start_long', 'trip_end_lat', 'trip_end_long',
                                                'travel_time', 'data_amount', 'trip_gps_ids', 'travel_time_mins',
                                                'start_distance', 'end_distance'])

    other_trips_summary = pd.DataFrame(columns=['device_id', 'trip_start_time', 'trip_end_time',
                                                'trip_start_lat', 'trip_start_long', 'trip_end_lat', 'trip_end_long',
                                                'travel_time', 'data_amount', 'trip_gps_ids', 'travel_time_mins',
                                                'start_distance', 'end_distance'])

    for i in kandy_trip_rows:
        device_id = bus_data.loc[i, 'deviceid']
        start_time = actul_captured_trips.loc[i, 'start_time']
        end_time = actul_captured_trips.loc[i + 1, 'end_time']
        start_lat = actul_captured_trips.loc[i, 'start_lat']
        start_long = actul_captured_trips.loc[i, 'start_long']
        end_lat = actul_captured_trips.loc[i + 1, 'end_lat']
        end_long = actul_captured_trips.loc[i + 1, 'end_long']
        start_distance = qick_distance(start_lat, start_long, start_point_lat, start_point_long)
        end_distance = qick_distance(end_lat, end_long, end_point_lat, end_point_long)
        travel_time = str(end_time - start_time)[7:]
        if travel_time == '':
            continue
        split_tra_time = travel_time.split(':')
        data_amount = actul_captured_trips.loc[i + 1, 'index'] - actul_captured_trips.loc[i, 'index']
        point_range = bus_data.loc[actul_captured_trips.loc[i, 'index']:actul_captured_trips.loc[i + 1, 'index'],
                      'id'].values
        travel_time_mins = int(split_tra_time[0]) * 60 + int(split_tra_time[1])
        data = [device_id, start_time, end_time, start_lat, start_long, end_lat, end_long, travel_time, data_amount,
                point_range, travel_time_mins, start_distance, end_distance]
        data_series = pd.Series(data, index=kandy_trips_summary.columns)
        kandy_trips_summary = kandy_trips_summary.append(data_series, ignore_index=True)
        kandy_trips_summary = kandy_trips_summary.dropna()  # Newly added to remove trips with no travel_time
        kandy_trips_summary = kandy_trips_summary.drop(
            kandy_trips_summary[kandy_trips_summary.travel_time_mins > route_max_travel_time].index)
        kandy_trips_summary = kandy_trips_summary.drop(
            kandy_trips_summary[
                kandy_trips_summary.start_distance > kandy_dis].index)
        kandy_trips_summary = kandy_trips_summary.drop(
            kandy_trips_summary[kandy_trips_summary.end_distance > other_dis].index)
        kandy_trips_summary = kandy_trips_summary.drop(
            kandy_trips_summary[kandy_trips_summary.data_amount > max_GPS_c].index)  # max_gps_count
        kandy_trips_summary = kandy_trips_summary.drop(
            kandy_trips_summary[kandy_trips_summary.data_amount < min_GPS_c].index)  # min_gps_count

    for i in other_trip_rows:
        device_id = bus_data.loc[i, 'deviceid']
        start_time = actul_captured_trips.loc[i, 'start_time']
        end_time = actul_captured_trips.loc[i + 1, 'end_time']
        start_lat = actul_captured_trips.loc[i, 'start_lat']
        start_long = actul_captured_trips.loc[i, 'start_long']
        end_lat = actul_captured_trips.loc[i + 1, 'end_lat']
        end_long = actul_captured_trips.loc[i + 1, 'end_long']
        start_distance = qick_distance(start_lat, start_long, 7.25723, 80.51956)
        end_distance = qick_distance(end_lat, end_long, 7.29135, 80.6333)
        travel_time = str(end_time - start_time)[7:]
        if travel_time == '':
            continue
        split_tra_time = travel_time.split(':')
        data_amount = actul_captured_trips.loc[i + 1, 'index'] - actul_captured_trips.loc[i, 'index']
        point_range = bus_data.loc[actul_captured_trips.loc[i, 'index']:actul_captured_trips.loc[i + 1, 'index'],
                      'id'].values
        travel_time_mins = int(split_tra_time[0]) * 60 + int(split_tra_time[1])
        data = [device_id, start_time, end_time, start_lat, start_long, end_lat, end_long, travel_time, data_amount,
                point_range, travel_time_mins, start_distance, end_distance]
        data_series = pd.Series(data, index=other_trips_summary.columns)
        other_trips_summary = other_trips_summary.append(data_series, ignore_index=True)
        other_trips_summary = other_trips_summary.dropna()  # Newly added to remove trips with no travel_time
        other_trips_summary = other_trips_summary.drop(
            other_trips_summary[other_trips_summary.travel_time_mins > route_max_travel_time].index)
        other_trips_summary = other_trips_summary.drop(
            other_trips_summary[
                other_trips_summary.start_distance > other_dis].index)
        other_trips_summary = other_trips_summary.drop(
            other_trips_summary[other_trips_summary.end_distance > kandy_dis].index)
        other_trips_summary = other_trips_summary.drop(
            other_trips_summary[other_trips_summary.data_amount > max_GPS_c].index)  # max_gps_count
        other_trips_summary = other_trips_summary.drop(
            other_trips_summary[other_trips_summary.data_amount < min_GPS_c].index)  # min_gps_count

    return kandy_trips_summary, other_trips_summary

def section_time_calculator(trips_from_direction, route_points):

    """add the time that buses had arrived to each section, with the approximate error"""

    for index, values in trips_from_direction.iterrows():
        selected_trip = dataset[dataset['id'].isin(values['trip_gps_ids'])].reset_index(drop=True)
        trip_zero_points = selected_trip[selected_trip['speed'] == 0]
        trip_nonzero_points = selected_trip[selected_trip['speed'] > 0]

        for i, rows in route_points[1:-1].iterrows():
            trip_zero_points[rows['point']] = list(map(qick_distance, trip_zero_points['latitude'], trip_zero_points['longitude'], [rows['latitude']] * len(trip_zero_points), [rows['longitude']] * len(trip_zero_points)))
            if qick_distance(trip_zero_points.nsmallest(1, rows['point'])['latitude'], trip_zero_points.nsmallest(1, rows['point'])['longitude'], rows['latitude'], rows['longitude']) < 50:
                trips_from_direction.loc[index, rows['point']] = trip_zero_points.nsmallest(1, rows['point'])['devicetime'].values
                selected_point = trip_zero_points.nsmallest(1, rows['point'])

                for j, vals in selected_point.iterrows():
                    trip_nonzero_points[rows['point']] = list(map(qick_distance, trip_nonzero_points['latitude'], trip_nonzero_points['longitude'], [vals['latitude']] * len(trip_nonzero_points), [vals['longitude']] * len(trip_nonzero_points)))
                    if (trip_nonzero_points.nsmallest(1, rows['point'])['devicetime'].values) > (trip_zero_points.nsmallest(1, rows['point'])['devicetime'].values):
                        trips_from_direction.loc[index,'from_' + rows['point']] = trip_nonzero_points.nsmallest(1, rows['point'])['devicetime'].values

                    else:
                        trips_from_direction.loc[index, 'from_' + rows['point']] = (trip_nonzero_points.nsmallest(2, rows['point'])['devicetime'].values)[-1]
                        if (trip_zero_points.nsmallest(1, rows['point'])['devicetime'].values) > (trip_nonzero_points.nsmallest(2, rows['point'])['devicetime'].values)[-1]:
                            trips_from_direction.loc[index, 'from_' + rows['point']] = (trip_nonzero_points.nsmallest(3, rows['point'])['devicetime'].values)[-1]
                            if (trip_zero_points.nsmallest(1, rows['point'])['devicetime'].values) > (trip_nonzero_points.nsmallest(3, rows['point'])['devicetime'].values)[-1]:
                                trips_from_direction.loc[index, 'from_' + rows['point']] = (trip_nonzero_points.nsmallest(4, rows['point'])['devicetime'].values)[-1]
                                if (trip_zero_points.nsmallest(1, rows['point'])['devicetime'].values) > (trip_nonzero_points.nsmallest(4, rows['point'])['devicetime'].values)[-1]:
                                    trips_from_direction.loc[index, 'from_' + rows['point']] = (trip_nonzero_points.nsmallest(5, rows['point'])['devicetime'].values)[-1]

            else:
                selected_trip[rows['point']] = list(map(qick_distance, selected_trip['latitude'], selected_trip['longitude'],[rows['latitude']] * len(selected_trip), [rows['longitude']] * len(selected_trip)))
                trips_from_direction.loc[index, rows['point']] = selected_trip.nsmallest(1, rows['point'])['devicetime'].values
                trips_from_direction.loc[index, 'from_' + rows['point']] = selected_trip.nsmallest(1, rows['point'])['devicetime'].values

            if trips_from_direction.loc[index, 'from_' + rows['point']] >= trips_from_direction.loc[index, rows['point']]:
                hms_time = str(trips_from_direction.loc[index, 'from_' + rows['point']] - trips_from_direction.loc[index, rows['point']])
                hms = str(hms_time)[7:15].split(':')
                trips_from_direction.loc[index, 'stop_time_at_' + rows['point']] = ((float(hms[0]) * 3600) + (float(hms[1]) * 60) + float(hms[2]))
            else:
                trips_from_direction.loc[index, rows['point']] = trips_from_direction.loc[index, 'from_' + rows['point']]
                hms_time = str(trips_from_direction.loc[index, 'from_' + rows['point']] - trips_from_direction.loc[index, rows['point']])
                hms = str(hms_time)[7:15].split(':')
                trips_from_direction.loc[index, 'stop_time_at_' + rows['point']] = ((float(hms[0]) * 3600) + (float(hms[1]) * 60) + float(hms[2]))
           
    return trips_from_direction

# function to convert dataframe to a csv file
def convert_df(df):
   return df.to_csv().encode('utf-8')

# end of the functions-------------------------------------------------------------------------------------
# read the uploaded datafile
global dataset
if uploaded_file is not None:
    try:
        dataset = pd.read_csv(uploaded_file, sep='\t', parse_dates=[4])
        # new column creation for the day, requires to filter the data
        dataset['time_day'] = dataset['devicetime'].dt.day
    except Exception as e:
        print(e)

# Analysis process
# dataframes to store the final results
trips_from_kandy = pd.DataFrame(columns=['device_id', 'trip_start_time', 'trip_end_time',
                                         'trip_start_lat', 'trip_start_long', 'trip_end_lat', 'trip_end_long',
                                         'travel_time', 'data_amount', 'trip_gps_ids', 'travel_time_mins',
                                         'start_distance', 'end_distance'])
trips_from_other = pd.DataFrame(columns=['device_id', 'trip_start_time', 'trip_end_time',
                                         'trip_start_lat', 'trip_start_long', 'trip_end_lat', 'trip_end_long',
                                         'travel_time', 'data_amount', 'trip_gps_ids', 'travel_time_mins',
                                         'start_distance', 'end_distance'])

# usage of function to identify the trips and travel times
for bus in gps_ids_list:
    bus_data = device_and_day_select(dataset, bus, date)
    captured_bus_trips = trip_capturing(bus_data)
    captured_reliable_bus_trips = reliable_trips(captured_bus_trips)
    if len(captured_reliable_bus_trips) > 0:
        kandy, other = actual_trips_summary(captured_reliable_bus_trips)
        trips_from_kandy = trips_from_kandy.append(kandy, ignore_index=True)
        trips_from_other = trips_from_other.append(other, ignore_index=True)

trips_from_kandy = trips_from_kandy.sort_values('trip_start_time').reset_index(drop=True)
trips_from_other = trips_from_other.sort_values('trip_start_time').reset_index(drop=True)

#  including the section wise travel times
points_table = pd.read_csv('route_points_n.csv')
points_table.columns = points_table.columns.str.replace(' ', '')
route_points = points_table[points_table['direction'] == selected_direction]
distances_table = pd.read_csv('kk_distances_n.csv')

trips_from_other_sections = section_time_calculator(trips_from_other, route_points)
trips_from_kandy_sections = section_time_calculator(trips_from_kandy, route_points)

# selecting the direction from given input
if selected_direction == selected_route:
    trips_from_selected_direction = trips_from_kandy_sections
else:
    trips_from_selected_direction = trips_from_other_sections

trips_from_selected_direction = section_time_calculator(trips_from_selected_direction, route_points)
st.subheader("Trips from " + selected_direction + " Direction")
st.write(trips_from_selected_direction)

trips_summary = convert_df(trips_from_selected_direction)

st.download_button(
   "Press to Download",
   trips_summary,
   "trips_summary.csv",
   "text/csv",
   key='download-csv'
)

#trips_from_selected_direction.to_csv('F:\Sahasara\Data\Bus route data\Kadugannawa\Outputs\\'+selected_direction+'_'+str(date)+'_summary.csv')
#trips_from_selected_direction.to_csv('F:\Sahasara\Data\Bus route data\Kadugannawa\Outputs\\'+selected_direction+'_summary_2.csv')

# travel time plotly graph
buses = trips_from_selected_direction['device_id'].unique()
grouped = trips_from_selected_direction.groupby(trips_from_selected_direction.device_id)

# busesOther = trips_from_other['device_id'].unique()
# groupedother = trips_from_other.groupby(trips_from_other.device_id)

########## Stop times columns
###filter columns with stop times
filter_col = [col for col in trips_from_selected_direction if col.startswith('stop_time_at')]
###make new dataframe with filtered data
stop_times_cols = trips_from_selected_direction[filter_col]
avg_stop_times = round(stop_times_cols.mean(axis=0), 1).to_list()

fig = go.Figure()
colorlist = ['#EBC0D4', '#937DFF', '#D07DFF', '#566E89', '#3B792B', '#297780', '#BDC08E', '#8EC09B', '#8EA5C0', '#A08EC0',
             '#C08E9A', '#CEBA81', '#8EBA42', '#348ABD', '#7A68A6', '#D55E00', '#0d0887', '#46039f', '#7201a8',
             '#9c179e', '#bd3786', '#d8576b', '#ed7953', '#fb9f3a', '#fdca26', '#f0f921']

location1 = distances_table.d1.to_list()
location1.append(None)
location2 = distances_table.d2.to_list()
#### Remove nan values
c_location2 = [x for x in location2 if str(x) != 'nan']
c_location2.append(None)
sec_dis_kandy = distances_table.main.to_list()
sec_dis_other = distances_table.other.to_list()
##### Remove nan values of direction with less no of bus halts
cleaned_sec_dis_other = [x for x in sec_dis_other if str(x) != 'nan']

speed_vals = []
no_of_trips = 0
tot_speeds = 0

for j, bus in enumerate(buses):
    selected_bus = grouped.get_group(bus).reset_index(drop=True)
    times = []
    locations = []
    sec_distances = []
    tra_times = []

    for i, values in selected_bus.iterrows():
        if selected_direction == 'Kandy-Kadugannawa':
            time = [values['trip_start_time'], values['Channel centre TD'], values['from_Channel centre TD'], values['Good shepherd'], values['from_Good shepherd'], values['Good shed'], values['from_Good shed'], values['High school'], values['from_High school'], values['Regal'], values['from_Regal'], values['Dhanasiri'], values['from_Dhanasiri'], values['Mulgampola'],values['from_Mulgampola'], values['Kingswood'], values['from_Kingswood'], values['Vision'], values['from_Vision'], values['Art Lanka'], values['from_Art Lanka'], values['Getambe'], values['from_Getambe'], values['Before Dangolla TD'], values['from_Before Dangolla TD'], values['Dangolla Junction'], values['from_Dangolla Junction'], values['Rajawatta'], values['from_Rajawatta'], values['Peradeniya Hospital'], values['from_Peradeniya Hospital'], values['In front of Garden TD'], values['from_In front of Garden TD'], values['Galaha Junction'], values['from_Galaha Junction'], values['Peradeniya Bridge TD'], values['from_Peradeniya Bridge TD'], values['Peradeniya'], values['from_Peradeniya'], values['Iriyagama'], values['from_Iriyagama'], values['Polgahamula'], values['from_Polgahamula'], values['Kuruppuarachchi stop'], values['from_Kuruppuarachchi stop'], values['JMC'], values['from_JMC'], values['Arpico Kiribathkumbura'], values['from_Arpico Kiribathkumbura'], values['Kiribathkumbura'], values['from_Kiribathkumbura'], values['Nanuoya Rail Gate TD'], values['from_Nanuoya Rail Gate TD'], values['Nanuoya junction'], values['from_Nanuoya junction'], values['Embilmeegama'], values['from_Embilmeegama'], values['Gadaladeniya Junction'], values['from_Gadaladeniya Junction'], values['Post-Office Pilimathalawa'], values['from_Post-Office Pilimathalawa'], values['Peoples bank Pilimathalawa'], values['from_Peoples bank Pilimathalawa'], values['Drivegreen'], values['from_Drivegreen'], values['Illukwatte Church'], values['from_Illukwatte Church'], values['Illukwatte'], values['from_Illukwatte'], values['Yatinuwara'], values['from_Yatinuwara'], values['Kadugannawa Hospital'], values['from_Kadugannawa Hospital'], values['Henawala'], values['from_Henawala'], values['Kadugannawa Ground'], values['from_Kadugannawa Ground'], values['Peoples bank Kadugannawa'], values['from_Peoples bank Kadugannawa'], values['trip_end_time'], None]
            times = times + time
            sec_distance = sec_dis_kandy + sec_dis_kandy[1:-1]
            sec_distance.sort()
            sec_distance.append(None)
            sec_distances = sec_distances + sec_distance
            tra_time = values['travel_time']
            tra_time = tra_time.split(":")
            location = location1
            no_of_trips = no_of_trips + 1
            
        else:
            time = [values['trip_start_time'], values['Peoples bank Kadugannawa'], values['from_Peoples bank Kadugannawa'], values['Kadugannawa Ground'], values['from_Kadugannawa Ground'], values['Henawala'], values['from_Henawala'], values['Medical Centre'], values['from_Medical Centre'], values['Yatinuwara'], values['from_Yatinuwara'], values['Illukwatte'], values['from_Illukwatte'], values['Illukwatte Church'], values['from_Illukwatte Church'], values['Drivegreen'], values['from_Drivegreen'], values['Peoples bank Pilimathalawa'], values['from_Peoples bank Pilimathalawa'], values['BOC Pilimathalawa'], values['from_BOC Pilimathalawa'], values['Gadaladeniya'], values['from_Gadaladeniya'], values['Food City'], values['from_Food City'], values['Seetha stop'], values['from_Seetha stop'], values['Embilmeegama'], values['from_Embilmeegama'], values['Jinadasa stop'], values['from_Jinadasa stop'], values['Yatinuwara Pradeshiya Sabha'], values['from_Yatinuwara Pradeshiya Sabha'], values['Ranawana'], values['from_Ranawana'], values['Nanuoya junction'], values['from_Nanuoya junction'], values['Kiribathkumbura'], values['from_Kiribathkumbura'], values['JMC'], values['from_JMC'], values['Kuruppuarachchi stop'], values['from_Kuruppuarachchi stop'], values['Polgahamula'], values['from_Polgahamula'], values['Iriyagama'], values['from_Iriyagama'], values['Peradeniya'], values['from_Peradeniya'], values['Galaha Junction'], values['from_Galaha Junction'], values['Garden stop'], values['from_Garden stop'], values['Hospital Bus Stop'], values['from_Hospital Bus Stop'], values['Rajawatta'], values['from_Rajawatta'], values['Dangolla Road'], values['from_Dangolla Road'], values['Getambe Rail Gate TD'], values['from_Getambe Rail Gate TD'], values['Mahanama'], values['from_Mahanama'], values['Royal Mall'], values['from_Royal Mall'], values['Amaya TD'], values['from_Amaya TD'], values['Mulgampola'], values['from_Mulgampola'], values['Laugfs Gas'], values['from_Laugfs Gas'], values['Sudhuhumpola'], values['from_Sudhuhumpola'], values['Deyiyanwela'], values['from_Deyiyanwela'], values['Kandy Hospital'], values['from_Kandy Hospital'], values['trip_end_time'], None]
            times = times + time
            sec_distance = cleaned_sec_dis_other + cleaned_sec_dis_other[1:-1]
            sec_distance.sort()
            sec_distance.append(None)
            sec_distances = sec_distances + sec_distance
            tra_time = values['travel_time']
            tra_time = tra_time.split(":")
            location = c_location2
            no_of_trips = no_of_trips + 1

        locations = locations + location
        tt_hrs = float(tra_time[0]) + float(tra_time[1])/60 + float(tra_time[2])/3600
        avg_speed = sec_distance[-2]/tt_hrs
        speed_vals.append(avg_speed)
        tot_speeds = tot_speeds + avg_speed
        fig.add_annotation(x=values['trip_end_time'], y=sec_distance[-2], text=round(avg_speed, 1), showarrow=False, yshift=15, align="center", font_size=10.5, textangle = 290)

    bus_number = route_numbers.loc[selected_bus.loc[0, 'device_id'], 'Bus_No']
    color = colorlist[j]
    fig.add_trace(go.Scatter(x=times, y= sec_distances , mode='lines+markers', name=str(bus_number), line=dict(color=color, width=2)))
    if selected_direction == 'Kandy-Kadugannawa':
        fig.update_layout(yaxis=dict(tickmode = 'array', tickvals = sec_distances , ticktext = [locations[0] +' : '+ str(sec_distances[0]), locations[1]+' : '+ str(sec_distances[1]), " ",locations[2]+' : '+ str(sec_distances[3])," ", locations[3]+' : '+ str(sec_distances[5])," ", locations[4]+' : '+ str(sec_distances[7])," ", locations[5]+' : '+ str(sec_distances[9])," ", locations[6]+' : '+ str(sec_distances[11])," ", locations[7]+' : '+ str(sec_distances[13])," ", locations[8]+' : '+ str(sec_distances[15]), " ", locations[9]+' : '+ str(sec_distances[17]), " ", locations[10]+' : '+ str(sec_distances[19])," ", locations[11]+' : '+ str(sec_distances[21])," ", locations[12]+' : '+ str(sec_distances[23]), " ", locations[13]+' : '+ str(sec_distances[25]), " ", locations[14]+' : '+ str(sec_distances[27]), " ", locations[15]+' : '+ str(sec_distances[29]), " ", locations[16]+' : '+ str(sec_distances[31]), " ", locations[17]+' : '+ str(sec_distances[33]), " ", locations[18]+' : '+ str(sec_distances[35]), " ", locations[19]+' : '+ str(sec_distances[37]), " ", locations[20] +' : ' + str(sec_distances[39]), " ", locations[21] +' : ' + str(sec_distances[41]), " ", locations[22] +' : '+ str(sec_distances[43]), " ", locations[23] +' : '+ str(sec_distances[45]), " ", locations[24] +' : '+ str(sec_distances[47]), " ", locations[25] +' : '+ str(sec_distances[49]), " ", locations[26] +' : '+ str(sec_distances[51]), " ", locations[27] +' : '+ str(sec_distances[53]), " ", locations[28] +' : '+ str(sec_distances[55]), " ", locations[29] +' : '+ str(sec_distances[57]), " ", locations[30] +' : '+ str(sec_distances[59]), " ", locations[31] +' : '+ str(sec_distances[61]), " ", locations[32] +' : '+ str(sec_distances[63]), " ", locations[33] +' : '+ str(sec_distances[65]), " ", locations[34] +' : '+ str(sec_distances[67]), " ", locations[35] +' : '+ str(sec_distances[69]), " ", locations[36] +' : '+ str(sec_distances[71]), " ", locations[37] +' : '+ str(sec_distances[73]), " ", locations[38] +' : '+ str(sec_distances[75]), " ", locations[39] +' : '+ str(sec_distances[77]), " ", locations[40] +' : '+ str(sec_distances[79])]))
    else:
        fig.update_layout(yaxis=dict(tickmode = 'array', tickvals = sec_distances , ticktext = [locations[0] +' : '+ str(sec_distances[0]), locations[1]+' : '+ str(sec_distances[1]), " ",locations[2]+' : '+ str(sec_distances[3])," ", locations[3]+' : '+ str(sec_distances[5])," ", locations[4]+' : '+ str(sec_distances[7])," ", locations[5]+' : '+ str(sec_distances[9])," ", locations[6]+' : '+ str(sec_distances[11])," ", locations[7]+' : '+ str(sec_distances[13])," ", locations[8]+' : '+ str(sec_distances[15]), " ", locations[9]+' : '+ str(sec_distances[17]), " ", locations[10]+' : '+ str(sec_distances[19])," ", locations[11]+' : '+ str(sec_distances[21])," ", locations[12]+' : '+ str(sec_distances[23]), " ", locations[13]+' : '+ str(sec_distances[25]), " ", locations[14]+' : '+ str(sec_distances[27]), " ", locations[15]+' : '+ str(sec_distances[29]), " ", locations[16]+' : '+ str(sec_distances[31]), " ", locations[17]+' : '+ str(sec_distances[33]), " ", locations[18]+' : '+ str(sec_distances[35]), " ", locations[19]+' : '+ str(sec_distances[37]), " ", locations[20] +' : ' + str(sec_distances[39]), " ", locations[21] +' : ' + str(sec_distances[41]), " ", locations[22] +' : '+ str(sec_distances[43]), " ", locations[23] +' : '+ str(sec_distances[45]), " ", locations[24] +' : '+ str(sec_distances[47]), " ", locations[25] +' : '+ str(sec_distances[49]), " ", locations[26] +' : '+ str(sec_distances[51]), " ", locations[27] +' : '+ str(sec_distances[53]), " ", locations[28] +' : '+ str(sec_distances[55]), " ", locations[29] +' : '+ str(sec_distances[57]), " ", locations[30] +' : '+ str(sec_distances[59]), " ", locations[31] +' : '+ str(sec_distances[61]), " ", locations[32] +' : '+ str(sec_distances[63]), " ", locations[33] +' : '+ str(sec_distances[65]), " ", locations[34] +' : '+ str(sec_distances[67]), " ", locations[35] +' : '+ str(sec_distances[69]), " ", locations[36] +' : '+ str(sec_distances[71]), " ", locations[37] +' : '+ str(sec_distances[73]), " ", locations[38] +' : '+ str(sec_distances[75]), " ", locations[39] +' : '+ str(sec_distances[77])]))


#####Average route speeds
if no_of_trips == 0:
    st.write('Do not have Bus trips')
    quit()
else:
    avg_route_speed = round((tot_speeds / no_of_trips), 1)

#####Annotation for stop times at bus halts
if selected_direction == 'Kandy-Kadugannawa':
    for i, m in zip(avg_stop_times, sec_dis_kandy[1:-1]):
        fig.add_annotation(xref="paper", x=1.026, y=m, text=i, showarrow=False, font_size=10)
else:
    for j, n in zip(avg_stop_times, cleaned_sec_dis_other[1:-1]):
        fig.add_annotation(xref="paper", x=1.026, y=n, text=j, showarrow=False, font_size=10)

#####Annotation for stop times Title
fig.add_annotation(text="Average  Stop  Times  in  Seconds (s)",
                  xref="paper", yref="paper",
                  x=1.05, y=0.5, showarrow=False, font_size=13, textangle=270)

####Annotation - Avg Speed title
fig.add_annotation(text="Average  Trip  Speeds  (km/h)",
                  xref="paper", yref="paper",
                  x=0.5, y=1.0001, showarrow=False, font_size=12)
#####Range Slider
fig.update_xaxes(rangeslider_visible=True, rangeslider_thickness = 0.05)

fig.update_layout(title='Time - Distance Graph from '+selected_direction, xaxis_title='Time', xaxis=dict(showgrid=False), yaxis_title = 'Route  Points  with  Distance (km)', width=1000, height=1400)
st.plotly_chart(fig, use_container_width=True)
