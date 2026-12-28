using System.Collections.Generic;

public class Rates
{
    public static decimal For(Dictionary<string, decimal> rates, string code) => rates[code];
}
