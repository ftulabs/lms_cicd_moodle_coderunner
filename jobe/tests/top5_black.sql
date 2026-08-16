-- A real T-SQL submission from the question bank. TOP N is T-SQL only, so this
-- exercises the sqlglot transpile as well as the sqlite3 renderer. The runner
-- wraps it in the same template CodeRunner uses and attaches the sample database.
SELECT TOP 5 p.Name, p.Color
FROM SalesLT_Product AS p
WHERE p.Color = 'Black'
ORDER BY p.ProductID ASC
