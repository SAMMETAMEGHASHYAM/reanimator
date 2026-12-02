// The three verified sample programs from samples/
// Content is embedded here so the frontend works without filesystem access.

export interface Sample {
  id: string
  name: string
  description: string
  verified: boolean
  source: string
}

export const SAMPLES: Sample[] = [
  {
    id: 'interest',
    name: 'Interest Calculator',
    description: 'Fixed-rate interest computation using COMPUTE ROUNDED. Verified equivalent over 500 inputs.',
    verified: true,
    source: `IDENTIFICATION DIVISION.
PROGRAM-ID. INTEREST.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 PRINCIPAL     PIC 9(7)V99.
01 RATE          PIC 9(3)V9(4).
01 YEARS         PIC 99.
01 INTEREST-AMT  PIC 9(9)V99.
01 TOTAL-AMT     PIC 9(9)V99.
PROCEDURE DIVISION.
MAIN-PARA.
    ACCEPT PRINCIPAL
    ACCEPT RATE
    ACCEPT YEARS
    COMPUTE INTEREST-AMT ROUNDED = PRINCIPAL * RATE * YEARS
    COMPUTE TOTAL-AMT = PRINCIPAL + INTEREST-AMT
    DISPLAY TOTAL-AMT
    STOP RUN.
`,
  },
  {
    id: 'payroll',
    name: 'Payroll Calculator',
    description: 'PERFORM n TIMES loop over employees. Computes gross pay, 20% tax, and net total. Verified equivalent.',
    verified: true,
    source: `IDENTIFICATION DIVISION.
PROGRAM-ID. PAYROLL.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 EMP-COUNT     PIC 99.
01 HOURS         PIC 99V9.
01 RATE          PIC 9(4)V99.
01 GROSS         PIC 9(6)V99.
01 TAX           PIC 9(5)V99.
01 NET           PIC 9(6)V99.
01 TOTAL-NET     PIC 9(8)V99.
PROCEDURE DIVISION.
MAIN-PARA.
    ACCEPT EMP-COUNT
    MOVE 0 TO TOTAL-NET
    PERFORM PAYROLL-LOOP EMP-COUNT TIMES
    DISPLAY TOTAL-NET
    STOP RUN.
PAYROLL-LOOP.
    ACCEPT HOURS
    ACCEPT RATE
    COMPUTE GROSS ROUNDED = HOURS * RATE
    COMPUTE TAX   ROUNDED = GROSS * 0.2
    SUBTRACT TAX FROM GROSS GIVING NET
    ADD NET TO TOTAL-NET.
`,
  },
  {
    id: 'ledger',
    name: 'Transaction Ledger',
    description: 'Running balance with signed fields and IF/ELSE branching. PERFORM UNTIL loop. Verified equivalent.',
    verified: true,
    source: `IDENTIFICATION DIVISION.
PROGRAM-ID. LEDGER.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 TXN-COUNT     PIC 99.
01 BALANCE       PIC S9(8)V99.
01 AMOUNT        PIC S9(6)V99.
01 TYPE-FLAG     PIC X.
01 IDX           PIC 99.
PROCEDURE DIVISION.
MAIN-PARA.
    ACCEPT TXN-COUNT
    MOVE 0 TO BALANCE
    MOVE 1 TO IDX
    PERFORM TXN-LOOP UNTIL IDX > TXN-COUNT
    DISPLAY BALANCE
    STOP RUN.
TXN-LOOP.
    ACCEPT TYPE-FLAG
    ACCEPT AMOUNT
    IF TYPE-FLAG = "C"
        ADD AMOUNT TO BALANCE
    ELSE
        SUBTRACT AMOUNT FROM BALANCE
    END-IF
    ADD 1 TO IDX.
`,
  },
]
