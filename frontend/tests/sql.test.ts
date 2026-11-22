import { describe, expect, test } from 'bun:test'

import { sqlRows, sqlSchema } from '@/lib/sql'

describe('sqlRows', () => {
  test('splits the runner output into rows and values', () => {
    expect(sqlRows('CSE | 3\nECE | NULL\n')).toEqual([
      ['CSE', '3'],
      ['ECE', 'NULL'],
    ])
  })

  test('no output is no rows', () => {
    expect(sqlRows('')).toEqual([])
  })

  test('a row whose only value is an empty string is kept', () => {
    expect(sqlRows('\nAlice\n')).toEqual([[''], ['Alice']])
    expect(sqlRows('Alice\r\n\r\n')).toEqual([['Alice'], ['']])
  })
})

describe('sqlSchema', () => {
  test('reads each table and its columns, leaving out constraints', () => {
    const script = `
      CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT NOT NULL, cgpa REAL CHECK (cgpa <= 10), dept_id INT,
        FOREIGN KEY (dept_id) REFERENCES dept(id));
      create table if not exists "dept" (id int, name varchar(20), PRIMARY KEY (id));
      INSERT INTO dept VALUES (1, 'CSE');`
    expect(sqlSchema(script)).toEqual([
      { name: 'students', columns: ['id', 'name', 'cgpa', 'dept_id'] },
      { name: 'dept', columns: ['id', 'name'] },
    ])
  })

  test('brackets and commas inside quoted text or comments are not structure', () => {
    const script = `CREATE TABLE people (id INT, note TEXT DEFAULT ')', -- the (odd) one
      tag TEXT DEFAULT 'a, b', age INT /* years ) */);`
    expect(sqlSchema(script)).toEqual([{ name: 'people', columns: ['id', 'note', 'tag', 'age'] }])
  })

  test('a script with no tables gives none', () => {
    expect(sqlSchema("INSERT INTO t VALUES ('(');")).toEqual([])
  })
})
