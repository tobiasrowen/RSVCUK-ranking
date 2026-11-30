## RSVCUK ranking calculator

grade_1 = 200
grade_2 = 100
grade_3 = 50

global numcomp
numcomp = int(input("Enter the number of competitors: "))


"""The Ranking will use the world sailing formula to calculate the rankings 
Ranking from the event will calculated using E(N-P+1)N"""

for i in range(numcomp):
    
    event = input("Enter the event name: ")
    position = int(input("Enter the position of the competitor: "))
    crew = input("Enter the crew name: ")
    event_grade = input("Nationals is grade 1, an open meeting is grade 2, and anything else is grade 3 however please email us to confirm eleigibility. \n Please enter the event grade number: ")
    
    if event_grade == "1":
        event_points = grade_1
    elif event_grade == "2":
        event_points = grade_2
    elif event_grade == "3":
        event_points = grade_3
    
    
    ##Calculate the points for the competitor using the formula E(N-P+1)N
    
    points = event_points * (numcomp - position + 1) / numcomp
    print(f"Competitor: {crew}, Points: {points}")