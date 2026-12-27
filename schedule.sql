SELECT t.name, s.start_hour, s.visit, s.status
FROM schedule s JOIN technicians t ON t.id=s.tech
WHERE s.day = CURRENT_DATE + 1
ORDER BY t.name, s.start_hour;
