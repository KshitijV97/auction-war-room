# Stage 1 valuation: points, FMV and the R14 verdict

Each season's features are cut at that season's auction date. The 2026 IPL season is held out for M4 and is never fitted or scored here (R6). A season is a verdict fold only when the model beats the baseline's Spearman; the 2025 fold is included in the verdict as R14 requires.

## Data

| Competition | Name | Matches | Player-match rows |
|---|---|---|---|
| ipl | Indian Premier League | 487 | 11277 |
| t20s | Men's T20 Internationals | 2843 | 62553 |
| sma | Syed Mushtaq Ali Trophy | 405 | 9045 |
| bbl | Big Bash League | 353 | 7814 |
| psl | Pakistan Super League | 243 | 5350 |
| cpl | Caribbean Premier League | 233 | 5127 |
| sat | SA20 | 130 | 2860 |
| ilt | International League T20 | 155 | 3651 |
| hnd | The Hundred | 201 | 4422 |
| ntb | Vitality Blast | 844 | 18570 |
| mlc | Major League Cricket | 109 | 2398 |

| Auction | Matched | Pool | Match rate |
|---|---|---|---|
| 2023 | 265 | 402 | 0.659 |
| 2024 | 196 | 332 | 0.590 |
| 2025 | 321 | 575 | 0.558 |
| 2026 | 154 | 369 | 0.417 |

## Strength factors

At the 2025 cutoff:

| Competition | Factor |
|---|---|
| bbl | 0.888 |
| cpl | 0.894 |
| hnd | 0.964 |
| ilt | 0.963 |
| ipl | 1.000 |
| mlc | 0.867 |
| ntb | 0.809 |
| psl | 0.836 |
| sat | 0.975 |
| sma | 0.673 |
| t20s | 0.958 |

## Per-season scores

| Season | Players | Share from prior | Model Spearman | Baseline Spearman |
|---|---|---|---|---|
| 2023 | 228 | 0.092 | 0.502 | 0.454 |
| 2024 | 220 | 0.050 | 0.492 | 0.505 |
| 2025 | 226 | 0.119 | 0.652 | 0.610 |

## Components

Per-match is the Spearman of predicted vs realised points per match on players who appeared. Matches is the mean absolute error against last-season appearances.

| Season | Per-match Spearman | Matches MAE | Baseline matches MAE |
|---|---|---|---|
| 2023 | 0.366 | 3.595 | 4.158 |
| 2024 | 0.177 | 3.570 | 4.145 |
| 2025 | 0.376 | 3.590 | 3.602 |

## Verdict

- **not usable**: The model does not beat the baseline in all three seasons. The interface serves the baseline instead (R18).

## FMV rate

The rate is the median of price over predicted season points on 2023 and 2024 sold players with history. The 2025 mega auction is a diagnostic only.

| Source | Rate (lakh/point) | 2025 diagnostic |
|---|---|---|
| Model | 0.588 | 1.070 |
| Baseline | 1.102 | 1.714 |

## Reading the numbers

A season has 220 to 230 scored players, so a fold's Spearman moves by a few hundredths with a handful of players. The match rate is the share of pool players linked to ball-by-ball history; unmatched players take the role prior and are flagged. Treat small gaps as noise.

## Appendix: unmatched pool players

**2023** (137):

Cameron Green, Avinash Singh, Mohit Sharma, Donovan Ferreira, Harpreet Bhatia, Upendra Singh Yadav, Nehal Wadhera, Abdul P A, Akash Vashisht, Bhagath Varma, Himanshu Sharma, Yudhvir Charak, Suyash Sharma, Shivam Singh, Duan Jansen, Mohit Rathee, Raghav Goyal, Prenelan Subrayen, Ashok Sharma, Kanwar Singh, Lone Muzaffar, Auqib Dar, Hemant Kumar, Ravi Sharma, Koushik Vasuki, Vasu Vats, Shubham Agrawal, Dev Lakra, Jitender Pal, Shubham Singh, Asad Jamil Ahmed, Aashish Bhatt, McKenny Clarke, Shubham Kapse, Gourav Koul, Raunak Kumar, Trilok Nag, Atal Bihari Rai, Rajeev Singh, Khizar Dafedar, Naman Dhir, Sahil Dhiwan, Sampark Gupta, Jordan Hermann, Salman Khan, Divyaansh Saxena, Purnank Tyagi, Prince Yadav, Shubham Garhwal, Deepesh Nailwal, Arjun Rapria, Rajandeep Singh, Digvesh Singh, Prerit Dutta, Ramakrishna Ghosh, Shubhang Hegde, Ayaz Khan, Akul Pandove, Garv Sangwan, Sammar Gajjar, Rajneesh Gurbani, Aditya Sarvate, Sagar Solanki, Chethan L.R., Chintal Gandhi, Shoun Roger, Gerald Coetzee, Evan Jones, Suryansh Shedge, Ravi Kumar, Vyshak Vijay Kumar, S.Ajith Ram, Tejas Baroka, Matthew Breetzke, Rahul Gahlaut, Sudip Gharami, C. Hari Nishaanth, Tanay Thyagarajann, Sanjay Yadav, Ajitesh Guruswamy, Suresh Kumar, Anmol Malhotra, Robin Minz, Agniv Pan, Abishek Porel, Basit Bashir, Nandre Burger, Rasikh Dar, Waseem Khanday, Ravi Kiran Majeti, Lukman Hussain Meriwala, Ankit Singh Rajpoot, Prithviraj Yarra, Mushtaq Beg, Rocky Bhasker, Sanjith Devaraj, Allah Mohammad, Bhuwan Rohilla, Aman Sharma, Anirudh Balachander, Gourav Choudhary, Saurav Chuahan, Arman Jaffer, Ayush Pandey, Sanjay Ramaswamy, Siddharth Yadav, Prayas Barman, B. Surya, Connor Esterhuizen, Mohd Arslan Khan, Mamidi Krishna, Fazil Makaya, Ateev Saini, Yashovardhan Singh, Ottneil Baartman, Gurnoor Singh Brar, Shahrukh Dar, Venkatesh Muralidhara, Aniket Choudhary, Christiaan Jonker, Pathum Nissaanka, Charith Asalanka, Sandeep Warrier, Lahiru Kumara, Dhananjaya Silva, Dunith Wellalage, Sheldon Cottrel, Barinder Sran, Fabian Allen, Karim Janat, Kusal Mendis, Dasun Shanaka, Dushmanta Chameera, Daryl Mitchell, Matt Henry, Mujeeb Rahman, Rassie Van Der Dussen

**2024** (136):

Harshal Patel, Shahrukh Khan, Kumar Kushagra, Shubham Dubey, Umesh Yadav, Jhye Richardson, Shardul Thakur, Robin Minz, M. Siddharth, Sushant Mishra, Mujeeb Rahman, Wanindu Hasaranga, Sumit Kumar, Gus Atkinson, Jhathavedh Subramanyan, Swastik Chhikara, Rasikh Dar, Arshin Kulkarni, Mohd. Arshad Khan, Shivalik Sharma, Tanay Thyagarajann, Vishwanath Pratap Singh, Prince Choudhary, Saurav Chuahan, Avanish Rao Aravelly, Kaushal Tambe, Utkarsh Singh, Akash Vashisht, Mohit Ahlawat, Gourav Choudhary, Harvik Desai, Shakir Gandhi, Bhagmender Lather, Anmol Malhotra, Nikhil Naik, William Salzmann, Nihal Ullal, Basit Bashir, Waseem Bashir, Sachin Bhosale, Devendra Singh Bora, Gurnoor Singh Brar, Saurabh Dubey, Vishal Godara, Money Grewal, Arpit Guleria, Shamar Joseph, Mohammed Kaif, Shubham Kapse, Devang Karamta, Ravi Kumar, Raj Limbani, Kwena Maphaka, Lukman Hussain Meriwala, Venkatesh Muralidhara, William O'Rourke, Manish Reddy, Monish Reddy, Akhin Sathar, Divesh Sharma, Ashok Sharma, Abhilash Shetty, Rahul Shukla, Manit Singh, Gurjapneet Singh, Prithvi Raj Yarra, Mujtaba Yousuf, Shubham Agrawal, Mustaq Beg, Chintal Gandhi, Allah Ghazanfar, Shreyas Gurav, Vishu Kashyap, Bhuwan Rohilla, Shivam Sharma, Digvesh Singh, B. Surya, Pankaj Yadav, Sahil Dhiwan, Raj Angad Bawa, Sarfaraz Khan, Kuldip Yadav, Pulkit Narang, Rithik Easwaran, Ansh Gosai, Azim Kazi, Bhupen Lalwani, Tanmay Mishra, Subhranshu Senapati, Naushad Shaikh, Dhruv Shorey, Virat Singh, P.A. Abdul, Murugan Abhishek, Jass Inder Baidwan, Writtick Chatterjee, Raj Chaudhary, Ravi Chauhan, Vineet Dhankhar, Duan Jansen, Mohammad Kaif, Aman Khan, Mohd Arslan Khan, Musheer Khan, Manvanth Kumar, Saurabh Kumar, Nasir Lone, Divij Mehra, Sanjay Pahal, Jitender Pal, Saumy Pandey, Ansh Patel, Pradosh Paul, Shubham Singh Pundir, Atal Rai, Suryansh Shedge, Jalaj Saxena, Ibrahim Zadran, Qais Ahamad, Charith Asalanka, Wiaan Mulder, Dasun Shanaka, Hanuma Vihari, Fareed Ahmad, Dushmanta Chameera, Lahiru Kumara, Barinder Sran, Sandeep Warrier, Kusal Mendis, Mohammad Waqar Salamkheil, Fabian Allen, Billy Stanlake, Finn Allen, Josh Inglis, Steve Smith, Rassie Van Der Dussen

**2025** (254):

Bhuvneshwar Kumar, Prasidh Krishna, Harshal Patel, Rasikh Dar, Wanindu Hasaranga, Syed Khaleel Ahmed, Allah  Ghazanfar, Abdul Samad, Nitish Rana, Josh Inglis, Shahbaz Ahamad, Mohit Sharma, Gurjapneet Singh, Moeen Ali, Vyshak Vijaykumar, Mohd. Arshad Khan, Gurnoor Singh Brar, Eshan Malinga, Vaibhav Suryavanshi, Shubham Dubey, Shamar Joseph, Dushmantha Chameera, Kamindu Mendis, Robin Minz, Vansh Bedi, Vipraj Nigam, Karn Sharma, Karun Nair, Madhav Tiwari, Zeeshan Ansari, Yudhvir Charak, Prince Yadav, Yuvraj Chaudhary, Vignesh Puthur, Bevan John Jacobs, Venkata Satyanarayana Penmetsa, Raj Angad Bawa, Shrijith Krishnan, Ashwani Kumar, Luvnith Sisodia, Pyla Avinash, Musheer Khan, Harnoor Pannu, Ashok Sharma, Kunal Rathore, Kumar Kartikeya Singh, Suryansh  Shedge, Abhinandan Singh, Swastik Chhikara, Aniket Verma, Sachin Baby, Andre Siddarth, Ramakrishna Ghosh, Kamlesh Nagarkoti, Manvanth Kumar L, Digvesh Singh, Aryan Juyal, Dinesh  Bana, Karteek Sharma, Tejasvi Singh, Siddharth Yadav, Saurabh Dubey, Aaqib Khan, Ankit Singh Rajpoot, Divesh Sharma, Kunal Singh Chibb, Yuvraj Chudasama, Deepak Devadiga, Ramesh Prasad, Shivam Shukla, Himanshu Singh, Tejpreet Singh, Musaif Ajaz, Akhil Rawat, Prateek Yadav, Abdul Bazith, Aman Khan, Sumit Kumar, Hardik Raj, M. Ajnas, Tejasvi Dahiya, Baba Indrajith, Muhammed  Khan, Bhagmender Lather, Baltej Dhanda, Ravi Kumar, Vineet Panwar, Vidyadhar Patil, Aradhya Shukla, Kiran Chormale, Ashish Dahariya, Tushar Raheja, Sarthak Ranjan, Abhijeet Tomar, Krish Bhagat, Sohraab Dhaliwal, Harsh Dubey, Raj Limbani, Sayed Irfan Aftab, Anirudh Chowdhary, Anshuman Hooda, Prashant Sai Painkra, Yeddala Reddy, Atharva Kale, Abhishek Nair, Vishwanath Pratap Singh, Nasir Lone, S. Midhun, Maramreddy Reddy, Jonty Sidhu, Faridoon Dawoodzai, Praful Hinge, Pankaj Jaswal, Vijay Kumar, Mujtaba Yousuf, Prayas Ray Barman, Jafar Jamal, Ayaz Khan, Rituraj Sharma, Kartik Chadha, Writtick Chatterjee, Rajneesh Gurbani, Ripal Patel, Akash Vashisht, Anirudh  Kanwar, Shubham Kapse, Atif Mushtaq, Dipesh Parwani, Manish Reddy, Chetan Sharma, Avinash Singh, Mayank Gusain, Girinath Reddy, Yajas Sharma, Sanjay Yadav, Samarth Nagraj, Abhishek Saini, Dumindu Sewmina, Pradyuman Kumar Singh, Vasu Vats, Mohamed Ali, Auqib Dar, Uday Saharan, Ayush Vartak, Sumit Kumar Beniwal, Nishunk Birla, Digvijay Deshmukh, Lakshay Jain, Duan Jansen, Kritagya Singh, P. Vignesh, Sabhay Chadha, Hemanth Kumar, Rohan Rana, Bharat Sharma, Ravi Yadav, Arjun Azad, Gaurav Gambhir, Shubham Garhwal, Tejasvi Jaiswal, Sairaj Patil, Kamal Tripathi, Prashant Chauhan, Yash Dabas, Dhruv Kaushik, Akash Parkar, Vijay Yadav, Hardik Tamore, Vishal  Godara, Vaisakh  Chandran, Tripuresh  Singh, Bipin  Saurabh, Sachin  Dhas, Ayush  Pandey, Virat  Singh, Utkarsh Singh, Upendra Singh Yadav, Madhav Kaushik, Pukhraj Mann, Avanish Aravelly, Harvik  Desai, Rajan Kumar, Sushant Mishra, Prince Choudhary, Prashant Solanki, Jhathavedh Subramanyan, Shashwat Rawat, Avneesh Sudha, Apoorv Wankhade, Rishi Dhawan, Mohammed Azharuddeen, L.R Chethan, Aryaman Singh Dhaliwal, Sanskar Rawat, Tanay Thyagarajann, Money Grewal, Basil Thampi, Shreyas Chavan, Jagadeesha Suchith, Roshan Waghsare, Bailapudi Yeswanth, Akshat Raghuwanshi, Vicky Ostwal, Shivalik Sharma, Salil Arora, Ajitesh Guruswamy, Himanshu Chauhan, Arpit Guleria, Nishanth Saranu, Kuldip Yadav, Prithviraj Yarra, Shubham Agrawal, Jass Inder Baidwan, Pulkit Narang, Saumy Pandey, Ayush Mhatre, Sumeet Verma, Emanjot Chahal, Mayank Rawat, Sonu Yadav, S. Rithik Easwaran, Anmol Malhotra, Pradosh Paul, Shoun  Roger, Jalaj Saxena, Ajay Ahlawat, Leus Du Plooy, Sandeep Warrier, Kusal Mendis, Kusal Perera, Zahir Khan Pakten, Jeffery Vandersay, Sediqullah Atal, Bhanuka Rajapaksa, Ibrahim Zadran, Sarfaraz Khan, Charith Asalanka, Dushan Hemantha, Wiaan Mulder, Dasun Shanaka, Junior Dala, Nangeyalia Kharote, Nahid Rana, Lahiru Kumara, Nathan Smith, Mayank Agarawal, Chris Green, Jhye Richardson, Shardul Thakur, Umesh Yadav, Steve Smith, Gus Atkinson, Rassie Van Der Dussen, Finn Allen

**2026** (215):

Cameron Green, Sarfaraz Khan, Wanindu Hasaranga, Finn Allen, Auqib Dar, Shivang Kumar, Prashant Veer, Kartik Sharma, Tejasvi Singh, Sushant Mishra, Ashok Sharma, Yash Raj Punja, Prashant Solanki, Danish Malewar, Aman Rao Perala, Akshat Raghuwanshi, Satvik Deswal, Aman Khan, Vicky Ostwal, Salil Arora, Ravi Singh, Sakib Hussain, Mohammad Izhar, Onkar Tarmale, Prithviraj Yarra, Sahil Parakh, Amit Kumar, Vishal Nishad, Praful Hinge, Krains Fuletra, Vihaan Malhotra, Sarthak Ranjan, Brijesh Sharma, Kanishk Chouhan, Daksh Kamra, Tanmay Agarwal, Jikku Bright, Yash Dicholkar, Rakibul Hasan, Naman Pushpak, Izaz Sawariya, Roshan Wagshare, R.S Ambrish, Macneil Noronha, R Rajkumar, Ninad Rathva, Sunny Sandhu, Shivalik Sharma, Siddharth Yadav, R.Sonu Yadav, Waseem Khanday, Atif Mushtaq, Atal Rai, C.Rakshann Readdi, Manish Reddy, Nishanth Saranu, Deependra Singh, Rajat Verma, Rohit Yadav, Emanjot Chahal, Shubhang Hegde, Bal Krishna, Khilan Patel, Hardik Raj, Shreevatsha Acharya, Sadek Hussain, Shubham Kapse, Aaqib Khan, Sabir Khan, Bayanda Majola, Srihari Nair, Aman Shekhawat, Himanshu Bisht, Shreyan Chakraborty, Mayank Gusain, Akash Pugazhanthi, Shubham Rana, Maramreddy Reddy, Sagar Solanki, Aryaman Singh Dhaliwal, Vishal Mandwal, Arfaz Mohammad, Mridul Surroch, Anuj Thakral, Parth Vats, Nitin Sai Yadav, Krish Bhagat, Prerit Dutta, Nasir Lone, Ishan Mulchandani, Akhil Scaria, Muhammed Sharafuddeen, K.Ajay Singh, Ritik Tada, Luckyrajsinh Vaghela, Mohamed Ali, Madhav Bajaj, Akshu Bajwa, Varun Raj Singh Bisht, Rishabh Chauhan, Dian Forrester, Dhurmil Matkar, Shiva Singh, Parikshit Valsangkar, Mani Sankar Mura Singh, Chama Milind, K.L. Shrijith, Swastik Chikara, Rahul Raj Namala, Virat Singh, Abhimanyu Easwaran, Rajesh Mohanty, Swastik Samal, Saransh Jain, Sooraj Sangaraju, Aarya Desai, Abhinav Tejrana, Kamlesh Nagarkoti, Edhen Tom, Ruchit Ahir, Vansh Bedi, Tushar Raheja, Raj Limbani, Kumar Kartikeya Singh, Ankit Kumar, Rohan Kunnummal, Pukhraj Mann, Salman Nizar, Yuvraj Chaudhary, Sairaj Patil, Rahul Buddhi, Saurav Chuahan, Yashvardhan Dalal, Abhishek Pathak, Vidyadhar Patil, PV.Satyanarayana Raju, Murugan Ashwin, Tejas Baroka, K.C. Cariappa, Kartik Chadha, Mohit Rathee, Bailapudi Yeswanth, Kunal Chandela, Ayush Doseja, Qamran Iqbal, M.Dheeraj Kumar, Arsh Kabir Ranga, Adarsh Singh, Raghav Goyal, Manvanth Kumar, Abid Mushtaq, Hritik Shokeen, Jagadeesha Suchith, Tanay Thyagarajann, Ajitesh Guruswamy, Siddharth Joon, Bipin Saurabh, Money Grewal, Arpit Guleria, Sunil Kumar, Divesh Sharma, Abhilash Shetty, Irfan Umair, Manan Bhardwaj, Shreyas Chavan, Parikshit Dhanak, Chintal Gandhi, Saumy Pandey, Jhathavedh Subramanyan, Sachin Dhas, Ahammed Imran, Ayaz Khan, Daniel Lategan, Siddhant Rana, Aaron Varghese, Abdul Bazith, Ripal Patel, Prince Rai, Utkarsh Singh, Ayush Vartak, Sanjay Yadav, Sayed Irfan Aftab, Esakkimuthu Ayyakutti, Pankaj Jaswal, Ravi Kumar, Rajan Kumar, Ishan Porel, Purav Agarwal, Rajvardhan Hangargekar, Arab Gul, Jalaj Saxena, Shubham Agrawal, K.M Asif, Karn Sharma, K.S. Bharat, Mayank Agarawal, Dasun Shanaka, Kusal Mendis, Viyaskanth Vijayakanth, Bevon-John Jacobs, Navdeep Saini, Muhammad Abbas, Nathan Smith, Sandeep Warrier, Md Shoriful Islam, Chris Green, Charith Asalanka, Mohammad Waqar Salamkheil, Wiaan Mulder, Kusal Perera, Jhye Richardson, Gus Atkinson, Jamie Smith, Mujeeb Rahman, Steve Smith
