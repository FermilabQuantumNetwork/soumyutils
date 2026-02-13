#!/usr/bin/python2.7

import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib as mpl
#import tkinter
#matplotlib.use('TkAgg')
import datetime
import math
import pymysql
import os
import time
import pandas as pd
import scipy.optimize






START_TIME_ARRAY=[]
END_TIME_ARRAY=[]


TABLE_NAME_TIME = '02_12_2025_10_02_34'
TABLE_NAME_TIME_singles = '02_12_2025_10_02_34'

#Both time bins
# adqtime_tab2=1
# adqtime_histo=1
# step_time = 20
# START_TIME_ARRAY.append('2025-12-02 10:02:50')
# END_TIME_ARRAY.append('2025-12-02 10:11:20')

# One time bin only
# adqtime_tab2=2
# adqtime_histo=1
# step_time = 60
# START_TIME_ARRAY.append('2025-12-02 10:14:59')
# END_TIME_ARRAY.append('2025-12-02 10:23:29')

#Low power
# adqtime_tab2=2
# adqtime_histo=1
# step_time = 60
# START_TIME_ARRAY.append('2025-12-02 10:34:08')
# END_TIME_ARRAY.append('2025-12-02 10:59:29')

#Low power looped scan over afternoon
# NUMBER_OF_SCANS_TO_AVERAGE = 10
# adqtime_tab2=2
# adqtime_histo=1
# step_time = 60
# START_TIME_ARRAY.append('2025-12-02 11:05:47')
# END_TIME_ARRAY.append('2025-12-02 11:31:08')
#
# START_TIME_ARRAY.append('2025-12-02 11:30:48')
# END_TIME_ARRAY.append('2025-12-02 11:56:10')
#
# START_TIME_ARRAY.append('2025-12-02 11:55:50')
# END_TIME_ARRAY.append('2025-12-02 12:21:11')
#
# START_TIME_ARRAY.append('2025-12-02 12:20:51')
# END_TIME_ARRAY.append('2025-12-02 12:46:13')
#
# START_TIME_ARRAY.append('2025-12-02 12:45:53')
# END_TIME_ARRAY.append('2025-12-02 13:11:14')
#
# START_TIME_ARRAY.append('2025-12-02 13:10:54')
# END_TIME_ARRAY.append('2025-12-02 13:36:15')
#
# START_TIME_ARRAY.append('2025-12-02 13:35:55')
# END_TIME_ARRAY.append('2025-12-02 14:01:17')
#
# START_TIME_ARRAY.append('2025-12-02 14:00:57')
# END_TIME_ARRAY.append('2025-12-02 14:26:18')
#
# START_TIME_ARRAY.append('2025-12-02 14:25:58')
# END_TIME_ARRAY.append('2025-12-02 14:51:20')
#
# START_TIME_ARRAY.append('2025-12-02 14:51:00')
# END_TIME_ARRAY.append('2025-12-02 15:16:21')

#Back up to higher power because vis was higher earlier. scan over night.
NUMBER_OF_SCANS_TO_AVERAGE = 10
adqtime_tab2=2
adqtime_histo=1
step_time = 60
START_TIME_ARRAY.append('2025-12-02 16:57:37')
END_TIME_ARRAY.append('2025-12-02 17:22:59')

START_TIME_ARRAY.append('2025-12-02 17:22:39')
END_TIME_ARRAY.append('2025-12-02 17:47:00')

START_TIME_ARRAY.append('2025-12-02 17:46:40')
END_TIME_ARRAY.append('2025-12-02 18:12:41')

START_TIME_ARRAY.append('2025-12-02 18:13:01')
END_TIME_ARRAY.append('2025-12-02 18:38:02')

START_TIME_ARRAY.append('2025-12-02 18:37:42')
END_TIME_ARRAY.append('2025-12-02 19:03:03')

START_TIME_ARRAY.append('2025-12-02 19:02:43')
END_TIME_ARRAY.append('2025-12-02 19:28:05')

START_TIME_ARRAY.append('2025-12-02 19:27:35')
END_TIME_ARRAY.append('2025-12-02 19:53:06')

START_TIME_ARRAY.append('2025-12-02 19:52:46')
END_TIME_ARRAY.append('2025-12-02 20:18:07')

START_TIME_ARRAY.append('2025-12-02 20:17:47')
END_TIME_ARRAY.append('2025-12-02 20:43:08')

START_TIME_ARRAY.append('2025-12-02 20:42:48')
END_TIME_ARRAY.append('2025-12-02 21:08:09')


zero_guess=343
steps = [288, 293, 323, 325, 327, 329, 331, 333, 335, 337, 339, 341, 343, 345, 347, 349, 351, 353, 355, 357, 359, 361, 363, 393, 398]


# array_start= np.array([zero_guess-55,zero_guess-50])
# array_end = np.array([zero_guess+50,zero_guess+55])
# array_middle = np.array([zero_guess-14,zero_guess-12,zero_guess-10,zero_guess-8,zero_guess-6,zero_guess-4,zero_guess -2,zero_guess,zero_guess+2,zero_guess+4,zero_guess+6,zero_guess+8,zero_guess+10,zero_guess+12,zero_guess+14])
# steps = np.concatenate((array_start,np.concatenate((array_middle,array_end),axis=None)),axis=None)
# #steps=array_middle




fourfold_data_2dlist= [[] for i in range(NUMBER_OF_SCANS_TO_AVERAGE)]
for k in range(NUMBER_OF_SCANS_TO_AVERAGE):

    START_TIME=START_TIME_ARRAY[k]
    END_TIME=END_TIME_ARRAY[k]
    #steps=np.arange(0,219,4)
    delay_step_times = step_time*np.ones(len(steps))
    print("steps: ", steps)
    print("steps length: ", len(steps))
    print("delay_step_times: ", delay_step_times)
    print("delay_step_times_length: ", len(delay_step_times))

    #START_TIME = '2023-04-17 19:14:40'
    #END_TIME = '2023-04-17 21:59:50'
    #TABLE_NAME_TIME = '17_04_2023_12_46_43'

    # connect to database

    path_to_file ="/home/fqnet/Software/FQNET/Coexistence_Swapping_2024Jan/HOM Dip/09-15-2025/"
    cur_file_base = os.path.basename(__file__)
    cur_file_name = os.path.splitext(cur_file_base)[0] + '_' + START_TIME.replace('-','_').replace(' ','_').replace(':','_')

    A0 = []
    B0=[]
    C0=[]
    D0 = []


    # These are the logic statements in tab 2
    Ch0,Ch1,Ch2,Ch3,Ch4,Ch5,Ch6,Ch7,Ch8,Ch9,Ch10 =[],[],[],[],[],[],[],[],[],[],[]


    time_tab1,time_tab2=[],[]


    max_two_fold = 0
    max_two_fold_norm = 0

    max_three_fold = 0
    max_three_fold_norm = 0

    rc_max = 0

    try:
            db_gui = pymysql.connect(host="192.168.2.3",
                                                     user="GUI3",
                                                     passwd="Teleport1536!",  # your password
                                                     db="INQNET_GUI")
            with db_gui.cursor(pymysql.cursors.DictCursor) as cur:
                    TABLE_NAME = "TAB1" + TABLE_NAME_TIME_singles
                    queryGUI = "SELECT A0, B0, C0, D0, datetime FROM "+TABLE_NAME+" WHERE datetime BETWEEN {ts %s} AND {ts %s}"
                    cur.execute(queryGUI, (START_TIME,END_TIME,))
                    row = cur.fetchone()
                    while row is not None:
                            A0.append(row["A0"])
                            B0.append(row["B0"])
                            C0.append(row["C0"])
                            D0.append(row["D0"])
                            # A1.append(row["A1"])
                            # B1.append(row["B1"])
                            # C1.append(row["C1"])
                            # D1.append(row["D1"])
                            # A2.append(row["A2"])
                            # B2.append(row["B2"])
                            # C2.append(row["C2"])
                            # D2.append(row["D2"])
                            time_tab1.append(row["datetime"])
                            row = cur.fetchone()


                    TABLE_NAME = "TAB2" + TABLE_NAME_TIME
                    queryGUI = "SELECT ch0, ch1, ch2, ch3, ch4, ch5, ch6, ch7, ch8, ch9, ch10, datetime FROM "+TABLE_NAME+" WHERE datetime BETWEEN {ts %s} AND {ts %s}"
                    cur.execute(queryGUI, (START_TIME,END_TIME,))
                    row = cur.fetchone()
                    print(queryGUI)

                    while row is not None:
                            Ch0.append(row["ch0"])
                            Ch1.append(row["ch1"])
                            Ch2.append(row["ch2"])
                            Ch3.append(row["ch3"])
                            Ch4.append(row["ch4"])
                            Ch5.append(row["ch5"])
                            Ch6.append(row["ch6"])
                            Ch7.append(row["ch7"])
                            Ch8.append(row["ch8"])
                            Ch9.append(row["ch9"])
                            Ch10.append(row["ch10"])
                            time_tab2.append(row["datetime"])
                            row = cur.fetchone()
            db_gui.close()

            time_tab2_first = str(time_tab2[0])
            time_tab2_last = str(time_tab2[-1])
            print(time_tab2_first)
            print(time_tab2_last)

            first_time_tab2 = datetime.datetime.strptime(time_tab2_first,'%Y-%m-%d %H:%M:%S')
            time_tab2_dt = []
            time_tab2_el_mins = []
            time_tab2_el = []

            time_histo_first = str(time_tab1[0])
            time_histo_last = str(time_tab1[-1])

            first_time_histo = datetime.datetime.strptime(time_histo_first,'%Y-%m-%d %H:%M:%S')
            time_histo_dt = []
            time_histo_el_mins = []
            time_histo_el = []


            for t in time_tab2:
                    t=str(t)
                    datime=datetime.datetime.strptime(t,'%Y-%m-%d %H:%M:%S')
                    elapsed = datime - first_time_tab2
                    time_tab2_dt.append(datime)#.time)
                    time_tab2_el.append(elapsed.total_seconds())
                    time_tab2_el_mins.append((elapsed.total_seconds())/60) #Convert elapsed time from seconds to minutes
            for t in time_tab1:
                    t=str(t)
                    datime=datetime.datetime.strptime(t,'%Y-%m-%d %H:%M:%S')
                    elapsed = datime - first_time_histo
                    time_histo_dt.append(datime)#.time)
                    time_histo_el.append(elapsed.total_seconds())
                    time_histo_el_mins.append((elapsed.total_seconds())/60) #Convert elapsed time from seconds to minutes






            time_histo_el=np.array(time_histo_el)
            time_tab2_el=np.array(time_tab2_el)

            # "axes are different lengths" problems often come down to a missing data point
            # in the database. Can fix by increasing end time to get additional point.
            print("Ch0 length: ", len(Ch0))
            print("Ch1 length: ", len(Ch1))
            print("Ch2 length: ", len(Ch2))
            print("Ch3 length: ", len(Ch3))
            print("Ch4 length: ", len(Ch4))
            print("Ch5 length: ", len(Ch5))
            print("Ch6 length: ", len(Ch6))
            print("Ch7 length: ", len(Ch7))
            print("Ch8 length: ", len(Ch8))
            print("Ch9 length: ", len(Ch9))
            print("Ch10 length: ", len(Ch10))


            '''
            csv_filename_histo= cur_file_name+"_histo.csv"
            csv_filename_tab2= cur_file_name+"_tab2.csv"
            df_histo =pd.DataFrame(list(zip(time_histo_el, A0, B0, C0, D0)))
            df_histo.columns=["time_histo_el_s", "A0", "B0", "C0", "D0"]
            df_histo.to_csv(path_to_file+csv_filename_histo)

            df_tab2 =pd.DataFrame(list(zip(time_tab2_el, Ch0,Ch1,Ch2,Ch3,Ch4,Ch5,Ch6,Ch7,Ch8,Ch9,Ch10)))
            df_tab2.columns=["time_histo_el_s", "ch0","ch1","ch2","ch3","ch4","ch5","ch6","ch7","ch8","ch9","ch10"]
            df_tab2.to_csv(path_to_file+csv_filename_tab2)
            '''
            time_histo_el_bin = []
            time_tab2_el_bin = []
            a0_bin = []
            # a1_bin = []
            # a2_bin = []
            b0_bin = []
            # b1_bin = []
            # b2_bin = []
            c0_bin = []
            # c1_bin = []
            # c2_bin = []
            d0_bin = []
            # d1_bin = []
            # d2_bin = []
            ch0_bin = []
            ch1_bin = []
            ch2_bin = []
            ch3_bin = []
            ch4_bin = []
            ch5_bin = []
            ch6_bin = []
            ch7_bin = []
            ch8_bin = []
            ch9_bin = []
            ch10_bin = []


            a0 = 0
            # a1 = 0
            # a2 = 0
            b0 = 0
            # b1 = 0
            # b2 = 0
            c0 = 0
            # c1 = 0
            # c2 = 0
            d0 = 0
            # d1 = 0
            # d2 = 0
            ch0 = 0
            ch1 = 0
            ch2 = 0
            ch3 = 0
            ch4 = 0
            ch5 = 0
            ch6 = 0
            ch7 = 0
            ch8 = 0
            ch9 = 0
            ch10 = 0

            j=0


            #Remove points
            skip = 0
            # for _ in range(skip):
            #     ch0.pop(0)
            #     ch0.pop(-1)

            arr_list = [Ch0,Ch1,Ch2,Ch3,Ch4,Ch5,Ch6,Ch7,Ch8,Ch9,Ch10]
            # modified_arr = []
            # for i,lst in enumerate(arr_list):
            #     arr_list[i] = lst[skip:-skip]
            Ch0 = arr_list[0]

            print("Ch0 len new", len(Ch0))

            for i in range(len(time_tab2_el)-skip):
                    ch0 = ch0+ Ch0[i]
                    ch1 = ch1 + Ch1[i]
                    ch2 = ch2 + Ch2[i]
                    ch3 = ch3 + Ch3[i]
                    ch4 = ch4 + Ch4[i]
                    ch5 = ch5 + Ch5[i]
                    ch6 = ch6 + Ch6[i]
                    ch7 = ch7 + Ch7[i]
                    ch8 = ch8 + Ch8[i]
                    ch9 = ch9 + Ch9[i]
                    ch10 = ch10 + Ch10[i]
                    if j < len(delay_step_times) and (i+1)%round(delay_step_times[j]/adqtime_tab2)==0:
			    # so only enter this if the current second 
                            #print(time_tab2_el[i]
                            time_tab2_el_bin.append(round(time_tab2_el[i]))
                            ch0_bin.append(ch0)
                            ch1_bin.append(ch1)
                            ch2_bin.append(ch2)
                            ch3_bin.append(ch3)
                            ch4_bin.append(ch4)
                            ch5_bin.append(ch5)
                            ch6_bin.append(ch6)
                            ch7_bin.append(ch7)
                            ch8_bin.append(ch8)
                            ch9_bin.append(ch9)
                            ch10_bin.append(ch10)

                            ch0 = Ch0[i]
                            ch1 = Ch1[i]
                            ch2 = Ch2[i]
                            ch3 = Ch3[i]
                            ch4 = Ch4[i]
                            ch5 = Ch5[i]
                            ch6 = Ch6[i]
                            ch7 = Ch7[i]
                            ch8 = Ch8[i]
                            ch9 = Ch9[i]
                            ch10 = Ch10[i]
                            j=j+1
                    #print(i, ch0, Ch0[i],ch0_bin)
            print("len ch0_bin: ", len(ch0_bin))
            print("len ch1_bin: ", len(ch1_bin))
            print("len ch2_bin: ", len(ch2_bin))
            print("len ch3_bin: ", len(ch3_bin))
            print("len ch4_bin: ", len(ch4_bin))
            print("len ch5_bin: ", len(ch5_bin))
            print("len ch6_bin: ", len(ch6_bin))
            print("len ch7_bin: ", len(ch7_bin))
            print("len ch8_bin: ", len(ch8_bin))
            print("len ch9_bin: ", len(ch9_bin))
            print("len ch10_bin: ", len(ch10_bin))

            #print(ch0_bin)
            #print(time_tab2_el)



            j=0
            for i in range(len(time_histo_el)):
                    a0 = a0 + A0[i]
                    # a1 = a1 + A1[i]
                    # a2 = a2 + A2[i]
                    b0 = b0 + B0[i]
                    # b1 = b1 + B1[i]
                    # b2 = b2 + B2[i]
                    c0 = c0 + C0[i]
                    # c1 = c1 + C1[i]
                    # c2 = c2 + C2[i]
                    d0 = d0 + D0[i]
                    # d1 = d1 + D1[i]
                    # d2 = d2 + D2[i]
                    if j < len(delay_step_times) and (i+1)%round(delay_step_times[j]/adqtime_histo)==0:
                            time_histo_el_bin.append(round(time_histo_el[i]))
                            a0_bin.append(a0)
                            # a1_bin.append(a1)
                            # a2_bin.append(a2)
                            b0_bin.append(b0)
                            # b1_bin.append(b1)
                            # b2_bin.append(b2)
                            c0_bin.append(c0)
                            # c1_bin.append(c1)
                            # c2_bin.append(c2)
                            d0_bin.append(d0)
                            # d1_bin.append(d1)
                            # d2_bin.append(d2)
                            a0 = A0[i]
                            # a1 = A1[i]
                            # a2 = A2[i]
                        b0 = B0[i]
                            # b1 = B1[i]
                            # b2 = B2[i]
                            c0 = C0[i]
                            # c1 = C1[i]
                            # c2 = C2[i]
                            d0 = D0[i]
                            # d1 = D1[i]
                            # d2 = D2[i]
                            j = j+1
            fourfold_data_2dlist[k] = ch6_bin

    except KeyboardInterrupt:
            print("Quit")
print(fourfold_data_2dlist)


# def sum_2d_list(list_2d):
#     """
#     Sums the elements of lists at the same index across a 2D list.
#
#     Args:
#         list_2d: A list of lists containing numerical values.
#
#     Returns:
#         A new list representing the element-wise sum of the input lists.
#         Returns an empty list if the input is empty or if sublists have different lengths.
#     """
#
#     first_list_len = len(list_2d[0])
#     count=0
#     for sublist in list_2d:
#         count+=1
#         print(sublist)
#         if len(sublist) != first_list_len:
#             print("One of the lists is not the same length!")
#             print("List ", sublist, "has length ",len(sublist), " while the first list had length ", first_list_len )
#             print("count = ",count)
#             return []
#
#     result = [sum(sublist[i] for sublist in list_2d) for i in range(first_list_len)]
#     return result

# ch6_bin_temp=sum_2d_list(fourfold_data_2dlist)
# ch6_bin.clear()
# ch6_bin=ch6_bin_temp
# print(ch6_bin)


#Stacked plot of all data

fig1, axs = plt.subplots(4,1, num=238, sharex = True)

histo_indices= range(0,len(time_histo_el))

tab1_data = [A0, B0, C0, D0]#, [Rb1, Rb2, Rb3], [Rc1, Rc2, Rc3]]
tab1_titles = ["Alice Herald (A0)","Charlie 1", "Charlie 2", "Bob Herald (D0)"]

for i in range(len(tab1_data)):
        axs[i].plot(time_histo_el[histo_indices[0]:histo_indices[-1]], tab1_data[i][histo_indices[0]:histo_indices[-1]],  linestyle = 'none', marker= '.', markersize=8)
        axs[i].set_ylabel(tab1_titles[i], fontsize =16)
axs[1].set_xlabel('Elapsed time (s)', fontsize =16)

##Saving Counts Plots into Disk
#fig1.savefig('counts_4f.png')
#fig1.savefig('counts_4f.pdf')
#        plt.show()i


#tab2_data=[ch1_bin,ch2_bin,ch6_bin,ch9_bin]
#tab2_data=[ch0_bin,ch3_bin,ch6_bin,ch10_bin]
tab2_data = [ch2_bin,ch4_bin,ch5_bin,ch6_bin]
#print(tab2_data)
#tab2_titles = ["A0_threefolds /60s", "D0_threefolds /60s","Combined Threefolds /60s", "Combined Fourfolds /60s"]
tab2_titles = ["2folds /2min","A3folds /2min","B3folds /2min","Fourfolds /2min"]

fig2, axs2 = plt.subplots(4,1, num=300, sharex = True)
for i in range(4):
    axs2[i].plot(steps,tab2_data[i],linestyle = 'none', marker = '.', markersize = 8)
    axs2[i].set_ylabel(tab2_titles[i], fontsize =16)
    axs2[i].set_xlabel('Relative Delay Tau (ps)', fontsize =16)
plt.show()

#
# fig3, axs3 = plt.subplots(2,1, num=300, sharex = True)
# for i in range(2):
#     axs3[i].plot(steps,tab2_data[i+4],linestyle = 'none', marker = '.', markersize = 8)
#     axs3[i].set_ylabel(tab2_titles[i+4], fontsize =16)
#     axs3[i].set_xlabel('Relative Delay Tau (ps)', fontsize =16)
# plt.show()

'''
plt.show()
mean_counts = np.mean(a0_bin)
normA0Array = np.array(a0_bin)/mean_counts

mean_counts = np.mean(b0_bin)
normB0Array = np.array(b0_bin)/mean_counts

mean_counts = np.mean(c0_bin)
normC0Array = np.array(c0_bin)/mean_counts

mean_counts = np.mean(d0_bin)
normD0Array = np.array(d0_bin)/mean_counts
'''


# fig4, axs4 = plt.subplots(2,1, num=400)
# axs4[0].plot(steps,tab2_data[6],linestyle = 'none', marker = '.', markersize = 8)
# axs4[0].set_ylabel(tab2_titles[6], fontsize =16)
# axs4[0].set_xlabel('Relative Delay Tau (ps)', fontsize =16)
# plt.show()
# '''
# '''
# fig5, axs5 = plt.subplots(4,1, num=300, sharex = True)
# for i in range(4):
#     axs5[i].plot(steps,tab2_data[i+7],linestyle = 'none', marker = '.', markersize = 8)
#     axs5[i].set_ylabel(tab2_titles[i+7], fontsize =16)
#     axs5[i].set_xlabel('Relative Delay Tau (ps)', fontsize =16)
# plt.show()



def fit_hom(tt, yy,ee, guess_t0, guess_C, guess_sigma):
    '''Fit sin to the input time sequence, and return fitting parameters "amp", "omega", "phase", "offset", "freq", "period" and "fitfunc"'''
    tt = np.array(tt)
    yy = np.array(yy)
    guess_V = 0.90   # excluding the zero frequency "peak", which is related to offset
    T = np.sqrt(0.5)
    R = np.sqrt(0.5)
    guess_T = np.sqrt(0.5)
    guess_R = np.sqrt(0.5)
    #guess_sigma = 140
    #guess_t0 = 240
    #guess_C = 100
    guess = np.array([guess_t0, guess_C, guess_V,guess_sigma])
    #guess = np.array([guess_t0, guess_C, guess_V,guess_sigma, guess_T, guess_R])
    #guess = np.array([guess_t0, guess_C, guess_V,guess_T,guess_R,guess_sigma])
    #def homfunc(t, C, V, sigma):  return C*(1-(2*V*R*T)/(R**2 + T**2)*np.exp(-((t-860)**2)/(2*sigma**2)))
    def homfunc(t, t0, C, V,sigma):  return C*(1-(2*V*R*T)/(R**2 + T**2)*np.exp(-((t-t0)**2)/(2*sigma**2)))
    #def homfunc(t, t0, C, V,sigma, T, R):  return C*(1-(2*V*R*T)/(R**2 + T**2)*np.exp(-((t-t0)**2)/(2*sigma**2)))
    popt, pcov = scipy.optimize.curve_fit(homfunc, tt, yy, sigma = ee, absolute_sigma=True, p0=guess, bounds=((-np.inf, -np.inf, -np.inf, -np.inf), (np.inf, np.inf, np.inf, np.inf)))
    #C, V, sigma = popt
    #t0, C, V, sigma = popt
    t0, C, V, sigma= popt
    #t0=guess_t0
    perr = np.sqrt(np.diag(pcov))
    fitfunc = lambda t: C*(1-(2*V*R*T)/(R**2 + T**2)*np.exp(-((t-t0)**2)/(2*sigma**2)))
    return {"t0": t0,"C": C, "V": V, "T": T, "R": R, "sigma": sigma, "fitfunc": fitfunc, "perr": perr}




#Plot Early fits
#plot(x_fit, y_fit, "-r", label =r"V = "+str(np.round(res["V"],3))+"$\pm$"+str(np.round(res["perr"][2],3)))

t0_guess_arr = [[343]]
tab2_data = [[ch6_bin]]
print("twofold raw visib: ", 1-(min(ch2_bin)/max(ch2_bin)))
print("threefold Alice heralding raw visib: ", 1-(min(ch4_bin)/max(ch4_bin)))
print("threefold Bob heralding raw visib: ", 1-(min(ch5_bin)/max(ch5_bin)))
print("fourfold raw visib: ", 1-(min(ch6_bin)/max(ch6_bin)))
ab2_titles = ["Hong-Ou-Mandel Interference"]
plt.rc('xtick', labelsize=20)
plt.rc('ytick', labelsize=20)
plt.rc('legend',fontsize=20)
fig, axs = plt.subplots(1,1,figsize = (10,8),num = 1000)
for i in range(1):
     for j in range(1):
         ax = axs#[i][j]
         print(i, j)
         y_data = tab2_data[i][j]#/normA0Array/normC0Array
         print("steps", len(steps))
         print("y_data",len(y_data))

         res = fit_hom(steps, y_data,np.sqrt(y_data),t0_guess_arr[i][j],max(y_data),15)
         print("perr is",res["perr"])
         x_fit = np.linspace(min(steps), max(steps), 100)
         y_fit = res["fitfunc"](x_fit)
         ax.errorbar(steps,y_data,np.sqrt(y_data),linestyle = 'none', marker = '.', markersize = 8)
         ax.plot(x_fit, y_fit, "-r", label =r"V = "+str(np.round(res["V"],3))+"$\pm$"+str(np.round(res["perr"][2],3))+", $t_0$ = "+str(np.round(res["t0"]))+", $\sigma$ = "+str(np.round(res["sigma"],1))+"$\pm$"+str(np.round(res["perr"][3],1)))
         #ax.plot(x_fit, y_fit, "-r", label =r"V = "+str(np.round(res["V"],3))+"$\pm$"+str(np.round(res["perr"][2],3)))
         #ax.set_title(ab2_titles[0],fontsize = 30)
         ax.legend()
         ax.set_xlabel('Delay Line Setting (ps)', fontsize =30)
         ax.set_ylabel("Four-fold Coincidences (/60s x10)", fontsize = 30)
         plt.subplots_adjust(top=0.957,bottom=0.075,left=0.101,right=0.962,hspace=0.405,wspace=0.2)
plt.tight_layout()
plt.show()

print("Raw Visibility: ", (np.max(y_data)-np.min(y_data))/np.max(y_data))



# fig3, axs3 = plt.subplots(4,1, num=400, sharex = True)
#
# for i in range(4):
#         axs3[i].plot(steps,
#         tab2_data[i]/normA0Array/normC0Array,
#          linestyle = 'none', marker = '.', markersize = 8)
#         axs3[i].set_ylabel(tab2_titles[i])
# axs3[3].set_xlabel('Delay Line Setting (ps)', fontsize =16)





def fit_hom(tt, yy,ee, guess_t0, guess_C, guess_sigma):
    '''Fit sin to the input time sequence, and return fitting parameters "amp", "omega", "phase", "offset", "freq", "period" and "fitfunc"'''
    tt = np.array(tt)
    yy = np.array(yy)
    guess_V = 0.90   # excluding the zero frequency "peak", which is related to offset
    T = np.sqrt(0.5)
    R = np.sqrt(0.5)
    guess_T = np.sqrt(0.5)
    guess_R = np.sqrt(0.5)
    #guess_sigma = 140
    #guess_t0 = 240
    #guess_C = 100
    guess = np.array([guess_t0, guess_C, guess_V,guess_sigma])
    #guess = np.array([guess_t0, guess_C, guess_V,guess_sigma, guess_T, guess_R])
    #guess = np.array([guess_t0, guess_C, guess_V,guess_T,guess_R,guess_sigma])
    #def homfunc(t, C, V, sigma):  return C*(1-(2*V*R*T)/(R**2 + T**2)*np.exp(-((t-860)**2)/(2*sigma**2)))
    def homfunc(t, t0, C, V,sigma):  return C*(1-(2*V*R*T)/(R**2 + T**2)*np.exp(-((t-t0)**2)/(2*sigma**2)))
    #def homfunc(t, t0, C, V,sigma, T, R):  return C*(1-(2*V*R*T)/(R**2 + T**2)*np.exp(-((t-t0)**2)/(2*sigma**2)))
    popt, pcov = scipy.optimize.curve_fit(homfunc, tt, yy, sigma = ee, absolute_sigma=True, p0=guess, bounds=((-np.inf, -np.inf, -np.inf, -np.inf), (np.inf, np.inf, np.inf, np.inf)))
    #C, V, sigma = popt
    #t0, C, V, sigma = popt
    t0, C, V, sigma= popt
    t0=guess_t0
    perr = np.sqrt(np.diag(pcov))
    fitfunc = lambda t: C*(1-(2*V*R*T)/(R**2 + T**2)*np.exp(-((t-t0)**2)/(2*sigma**2)))
    return {"t0": t0,"C": C, "V": V, "T": T, "R": R, "sigma": sigma, "fitfunc": fitfunc, "perr": perr}



# t0_guess_arr = [zero_guess,zero_guess,zero_guess,zero_guess]
# fig, axs = plt.subplots(4,1,figsize = (12,8),num = 1000)
# for i in range(4):
#         ax = axs[i]
#         print(i)
#         y_data = tab2_data[i]/normA0Array/normC0Array
#         res = fit_hom(steps, y_data,np.sqrt(y_data),t0_guess_arr[i],max(y_data),40)
#         print(res["perr"])
#         x_fit = np.linspace(min(steps), max(steps), 100)
#         y_fit = res["fitfunc"](x_fit)
#         ax.errorbar(steps,y_data,np.sqrt(y_data),linestyle = 'none', marker = '.', markersize = 8)
#         ax.plot(x_fit, y_fit, "-r", label =
#                 r"V = "+str(np.round(res["V"],3))+"$\pm$"+str(np.round(res["perr"][2],3)))#+", $t_0$ = "+str(t0_guess_arr[i])+", $\sigma$ = "+str(np.round(res["sigma"],1))+"$\pm$"+str(np.round(res["perr"][3],1)))
#         ax.set_title(tab2_titles[i])
#         ax.legend()
# axs[3].set_xlabel('Delay Line Setting (ps)', fontsize =12)
# plt.subplots_adjust(top=0.957,bottom=0.075,left=0.101,right=0.962,hspace=0.405,wspace=0.2)
