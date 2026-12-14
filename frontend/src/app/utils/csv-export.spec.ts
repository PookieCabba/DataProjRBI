import { toCsv } from './csv-export';

describe('toCsv', () => {
  it('builds header row and uses CRLF line endings', () => {
    const csv = toCsv(['UCIC', 'CUSTOMER_NAME'], [['UC000001', 'Asha']]);
    expect(csv).toBe('UCIC,CUSTOMER_NAME\r\nUC000001,Asha');
  });

  it('escapes commas, double quotes, and line breaks', () => {
    const csv = toCsv(
      ['name', 'note'],
      [
        ['Kapoor, Sons', 'He said "hello"'],
        ['Multi\nLine', 'Another\r\nBreak'],
      ]
    );

    expect(csv).toBe(
      'name,note\r\n' +
        '"Kapoor, Sons","He said ""hello"""\r\n' +
        '"Multi\nLine","Another\r\nBreak"'
    );
  });

  it('converts null and undefined values to empty cells', () => {
    const csv = toCsv(['a', 'b', 'c'], [[null, undefined, 'ok']]);
    expect(csv).toBe('a,b,c\r\n,,ok');
  });

  it('prefixes formula-injection characters (=, +, -, @) with a single quote', () => {
    const csv = toCsv(
      ['c1', 'c2', 'c3', 'c4'],
      [['=SUM(A1)', '@cmd', '+1+1', '-cmd']]
    );
    expect(csv).toBe("c1,c2,c3,c4\r\n'=SUM(A1),'@cmd,'+1+1,'-cmd");
  });

  it('does not prefix normal negative numbers', () => {
    const csv = toCsv(['num', 'str_num', 'decimal'], [[-5, '-5', -12.34]]);
    expect(csv).toBe('num,str_num,decimal\r\n-5,-5,-12.34');
  });
});

