module {
  %0 = tinygpu.global_id
  %1 = tinygpu.const 4
  %2 = tinygpu.divu %0, %1
  %3 = tinygpu.mul %2, %1
  %4 = tinygpu.sub %0, %3
  %5 = tinygpu.const 4
  %6 = tinygpu.mul %2, %5
  %7 = tinygpu.const 0
  %8 = tinygpu.const 0
  %9 = tinygpu.add %6, %8
  %10 = tinygpu.const 16
  %11 = tinygpu.add %4, %10
  %12 = tinygpu.load %9
  %13 = tinygpu.load %11
  %14 = tinygpu.mul %12, %13
  %15 = tinygpu.add %7, %14
  %16 = tinygpu.const 1
  %17 = tinygpu.add %6, %16
  %18 = tinygpu.const 20
  %19 = tinygpu.add %4, %18
  %20 = tinygpu.load %17
  %21 = tinygpu.load %19
  %22 = tinygpu.mul %20, %21
  %23 = tinygpu.add %15, %22
  %24 = tinygpu.const 2
  %25 = tinygpu.add %6, %24
  %26 = tinygpu.const 24
  %27 = tinygpu.add %4, %26
  %28 = tinygpu.load %25
  %29 = tinygpu.load %27
  %30 = tinygpu.mul %28, %29
  %31 = tinygpu.add %23, %30
  %32 = tinygpu.const 3
  %33 = tinygpu.add %6, %32
  %34 = tinygpu.const 28
  %35 = tinygpu.add %4, %34
  %36 = tinygpu.load %33
  %37 = tinygpu.load %35
  %38 = tinygpu.mul %36, %37
  %39 = tinygpu.add %31, %38
  %40 = tinygpu.const 32
  %41 = tinygpu.add %0, %40
  tinygpu.store %41, %39
  tinygpu.ret
}

