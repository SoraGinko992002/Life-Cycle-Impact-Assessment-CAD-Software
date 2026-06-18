def convertToTrees(number):
    result = 'Carbon equivalent of this \nmany trees:\n'
    i = 0
    total = 0
    if number < 2600.0:
        result+='\U0001F331'
        return result
    while number > 2600.0:
        result += '\U0001F333'
        number -= 2600.0
        i+=1
        total+=1
        if i>8:
            result+='\n'
            i = 0
        if total > 200:
            result = "Too many trees for this GUI "
            return result
    result+='\n %s trees' %total
    return result